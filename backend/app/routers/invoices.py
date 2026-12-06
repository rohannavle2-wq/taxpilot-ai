"""Invoices: create with deterministic totals, list, PDF, status transitions."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import audit, client_ip, current_user, owned_or_404, writer
from app.engines.gst import compute_invoice
from app.engines.money import D, q2
from app.models import Invoice, InvoiceItem, User
from app.schemas import InvoiceIn, InvoiceOut
from app.services.pdf import invoice_pdf

router = APIRouter(prefix="/api/invoices", tags=["invoices"])

STATUSES = {"draft", "sent", "paid", "overdue"}


def next_invoice_number(db: Session, user: User) -> str:
    """Sequential per user per financial year: TP/25-26/0007."""
    fy = user.financial_year.replace("FY", "").replace("-", "-")  # FY2025-26 -> 2025-26
    short = fy.split("-")
    series = f"TP/{short[0][-2:]}-{short[1]}/" if len(short) == 2 else "TP/"
    count = db.scalar(
        select(func.count(Invoice.id)).where(
            Invoice.user_id == user.id, Invoice.number.like(f"{series}%")
        )
    ) or 0
    return f"{series}{count + 1:04d}"


@router.get("", response_model=list[InvoiceOut])
def list_invoices(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    limit: int = 50,
) -> list[Invoice]:
    stmt = (
        select(Invoice)
        .where(Invoice.user_id == user.id)
        .options(selectinload(Invoice.items))
        .order_by(Invoice.invoice_date.desc(), Invoice.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


@router.post("", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceIn,
    request: Request,
    user: User = Depends(writer),
    db: Session = Depends(get_db),
) -> Invoice:
    place = payload.place_of_supply_state or payload.client_state_code
    interstate = place != user.state_code

    lines = [
        {
            "description": item.description,
            "hsn_sac": item.hsn_sac,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "gst_rate": item.gst_rate if payload.is_gst else Decimal("0"),
        }
        for item in payload.items
    ]
    result = compute_invoice(lines, is_interstate=interstate, on=payload.invoice_date)

    number = payload.number or next_invoice_number(db, user)
    if db.scalar(
        select(Invoice).where(Invoice.user_id == user.id, Invoice.number == number)
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Invoice number {number} already exists")

    invoice = Invoice(
        user_id=user.id,
        number=number,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        client_name=payload.client_name,
        client_gstin=payload.client_gstin,
        client_state_code=payload.client_state_code,
        place_of_supply_state=place,
        is_gst=payload.is_gst,
        subtotal=result.taxable_value,
        cgst=result.cgst,
        sgst=result.sgst,
        igst=result.igst,
        total=result.rounded_total,
        rounding_adjustment=result.rounding_adjustment,
        status="draft",
        notes=payload.notes,
    )
    for index, line in enumerate(result.lines):
        invoice.items.append(
            InvoiceItem(
                position=index,
                description=line.description,
                hsn_sac=line.hsn_sac,
                quantity=line.quantity,
                unit_price=line.unit_price,
                gst_rate=line.gst_rate,
                taxable_value=line.taxable_value,
                cgst=line.cgst,
                sgst=line.sgst,
                igst=line.igst,
                line_total=line.line_total,
            )
        )
    db.add(invoice)
    db.flush()
    audit(
        db, user=user, action="create", entity="invoice", entity_id=invoice.id,
        payload={
            "number": number, "total": str(invoice.total), "client": payload.client_name,
            "warnings": result.warnings,
        },
        ip=client_ip(request),
    )
    db.commit()
    db.refresh(invoice)
    return invoice


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Invoice:
    return owned_or_404(db, Invoice, invoice_id, user)


@router.patch("/{invoice_id}/status", response_model=InvoiceOut)
def set_status(
    invoice_id: str,
    new_status: str,
    request: Request,
    user: User = Depends(writer),
    db: Session = Depends(get_db),
) -> Invoice:
    if new_status not in STATUSES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Status must be one of {sorted(STATUSES)}")
    invoice = owned_or_404(db, Invoice, invoice_id, user)
    before = invoice.status
    invoice.status = new_status
    audit(
        db, user=user, action="update", entity="invoice", entity_id=invoice.id,
        payload={"status": {"from": before, "to": new_status}}, ip=client_ip(request),
    )
    db.commit()
    db.refresh(invoice)
    return invoice


@router.get("/{invoice_id}/pdf")
def download_pdf(invoice_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Response:
    invoice = owned_or_404(db, Invoice, invoice_id, user)
    pdf = invoice_pdf(invoice, user)
    filename = f"{invoice.number.replace('/', '-')}.pdf".replace(" ", "_")
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(
    invoice_id: str, request: Request, user: User = Depends(writer), db: Session = Depends(get_db)
) -> None:
    invoice = owned_or_404(db, Invoice, invoice_id, user)
    if invoice.status != "draft":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Only draft invoices can be deleted — a sent invoice is a tax document.",
        )
    audit(db, user=user, action="delete", entity="invoice", entity_id=invoice_id,
          payload={"number": invoice.number}, ip=client_ip(request))
    db.delete(invoice)
    db.commit()


@router.get("/meta/next-number")
def preview_next_number(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return {"number": next_invoice_number(db, user)}
