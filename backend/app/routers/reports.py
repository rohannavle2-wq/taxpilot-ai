"""Reports: P&L, balance sheet, cash flow, GST summary, dashboard, PDF exports."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import current_user
from app.engines.gst import gst_summary as compute_gst_summary
from app.engines.income_tax import compute_income_tax
from app.engines.money import D, inr, q2
from app.engines.statements import (
    balance_sheet,
    cash_flow,
    dashboard_kpis,
    monthly_overview,
    profit_and_loss,
)
from app.models import Invoice, Transaction, User
from app.rules import RulesNotVerifiedError
from app.services.pdf import report_pdf

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _rows(db: Session, user: User) -> list[dict]:
    txns = db.scalars(
        select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.txn_date)
    ).all()
    return [
        {
            "id": t.id,
            "txn_date": t.txn_date,
            "kind": t.kind,
            "amount": str(q2(D(t.amount))),
            "category": t.category,
            "gst_rate": str(D(t.gst_rate)),
            "gst_amount": str(q2(D(t.gst_amount))),
            "counterparty": t.counterparty,
        }
        for t in txns
    ]


@router.get("/pnl")
def pnl(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    start: date | None = None,
    end: date | None = None,
) -> dict:
    return profit_and_loss(_rows(db, user), start=start, end=end)


@router.get("/balance-sheet")
def bs(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = _rows(db, user)
    gst = compute_gst_summary(rows)
    invoices = db.scalars(
        select(Invoice).where(Invoice.user_id == user.id, Invoice.status.in_(["sent", "overdue"]))
    ).all()
    receivable = sum((D(i.total) for i in invoices), Decimal("0"))
    return balance_sheet(rows, receivables=receivable, gst_payable=D(gst["net_payable"]))


@router.get("/cash-flow")
def cf(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    start: date | None = None,
    end: date | None = None,
) -> dict:
    return cash_flow(_rows(db, user), start=start, end=end)


@router.get("/gst-summary")
def gst(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    start: date | None = None,
    end: date | None = None,
) -> dict:
    rows = _rows(db, user)
    if start:
        rows = [r for r in rows if r["txn_date"] >= start]
    if end:
        rows = [r for r in rows if r["txn_date"] <= end]
    return compute_gst_summary(rows)


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = _rows(db, user)
    gst = compute_gst_summary(rows)

    income = sum((D(r["amount"]) for r in rows if r["kind"] == "income"), Decimal("0"))
    estimated = None
    tax_status = "needs_ca_review"
    try:
        estimate = compute_income_tax(
            financial_year=user.financial_year,
            gross_income=income,
            regime="new_regime",
            salaried=True,
        )
        estimated = D(estimate["total_tax"])
        tax_status = "estimate"
    except RulesNotVerifiedError:
        estimated = None
        tax_status = "needs_ca_review"

    recent = sorted(rows, key=lambda r: (r["txn_date"], r["id"]), reverse=True)[:8]
    invoice_rows = db.scalars(
        select(Invoice).where(Invoice.user_id == user.id).order_by(Invoice.invoice_date.desc()).limit(5)
    ).all()

    return {
        "kpis": dashboard_kpis(
            rows,
            estimated_tax=estimated,
            gst_output=D(gst["output_tax"]),
            gst_itc=D(gst["input_tax_credit"]),
        ),
        "tax_status": tax_status,
        "financial_year": user.financial_year,
        "monthly": monthly_overview(rows),
        "gst": gst,
        "recent_transactions": recent,
        "recent_invoices": [
            {
                "id": i.id,
                "number": i.number,
                "client_name": i.client_name,
                "total": str(q2(D(i.total))),
                "status": i.status,
                "invoice_date": i.invoice_date.isoformat(),
            }
            for i in invoice_rows
        ],
    }


@router.get("/export/{kind}.pdf")
def export_pdf(
    kind: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    start: date | None = None,
    end: date | None = None,
) -> Response:
    rows = _rows(db, user)
    period = f"{start or 'start'} to {end or 'today'}"
    if kind == "pnl":
        data = profit_and_loss(rows, start=start, end=end)
        sections = [
            {"heading": "Revenue", "rows": [(l["label"], inr(D(l["amount"]))) for l in data["revenue"]["lines"]]
             + [("Total revenue", inr(D(data["revenue"]["total"])))]},
            {"heading": "Expenses", "rows": [(l["label"], inr(D(l["amount"]))) for l in data["expenses"]["lines"]]
             + [("Total expenses", inr(D(data["expenses"]["total"])))]},
            {"heading": "Result", "rows": [("Net profit", inr(D(data["net_profit"]))),
                                           ("Net margin", f"{data['net_margin_percent']}%")],
             "note": "Revenue and expenses are net of GST."},
        ]
        title = "Profit & Loss Statement"
    elif kind == "gst":
        data = compute_gst_summary(rows)
        sections = [
            {"heading": "GST position", "rows": [
                ("Output tax", inr(D(data["output_tax"]))),
                ("Input tax credit", inr(D(data["input_tax_credit"]))),
                ("Net payable", inr(D(data["net_payable"]))),
                ("Carry-forward credit", inr(D(data["carry_forward"]))),
            ]},
            {"heading": "By rate", "rows": [
                (f"{b['rate']}%", f"Taxable {inr(D(b['taxable']))} · Tax {inr(D(b['tax']))}")
                for b in data["by_rate"]
            ]},
        ]
        title = "GST Summary"
    elif kind == "balance-sheet":
        data = bs(user=user, db=db)
        sections = [
            {"heading": "Assets", "rows": [(l["label"], inr(D(l["amount"]))) for l in data["assets"]["lines"]]
             + [("Total assets", inr(D(data["assets"]["total"])))]},
            {"heading": "Liabilities", "rows": [(l["label"], inr(D(l["amount"]))) for l in data["liabilities"]["lines"]]
             + [("Total liabilities", inr(D(data["liabilities"]["total"])))]},
            {"heading": "Equity", "rows": [(l["label"], inr(D(l["amount"]))) for l in data["equity"]["lines"]]
             + [("Total equity", inr(D(data["equity"]["total"])))], "note": data["notes"][0]},
        ]
        title = "Balance Sheet"
    else:
        return Response(status_code=404, content=b"Unknown report")

    pdf = report_pdf(title, f"{user.business_name or user.full_name} · {period}", sections)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{kind}.pdf"'},
    )
