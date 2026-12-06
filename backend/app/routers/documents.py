"""Document upload + OCR + deterministic field extraction.

PDF: pdfplumber text layer. Images: Tesseract via pytesseract when the binary
is installed, otherwise the document is stored and marked
`ocr_unavailable` rather than pretending to read it.
"""
from __future__ import annotations

import io
import re
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import audit, client_ip, current_user, writer
from app.engines.money import D, q2
from app.models import Document, User
from app.schemas import DocumentOut

router = APIRouter(prefix="/api/documents", tags=["documents"])

GSTIN_RE = re.compile(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b")
DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b")
AMOUNT_RE = re.compile(r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE)
INVOICE_NO_RE = re.compile(r"(?:invoice|bill|inv)[\s#:.-]*([A-Z0-9/_-]{3,20})", re.IGNORECASE)


def _ocr_available() -> tuple[bool, str]:
    try:
        import pytesseract  # noqa: F401

        pytesseract.get_tesseract_version()
        return True, "tesseract"
    except Exception as exc:  # noqa: BLE001
        return False, f"tesseract unavailable ({type(exc).__name__})"


def extract_text(blob: bytes, content_type: str, filename: str) -> tuple[str, str]:
    """Return (text, method). Raises nothing — reports what it could do."""
    if content_type == "application/pdf" or filename.lower().endswith(".pdf"):
        try:
            import pdfplumber

            with pdfplumber.open(io.BytesIO(blob)) as pdf:
                pages = [page.extract_text() or "" for page in pdf.pages[:8]]
            text = "\n".join(pages).strip()
            if text:
                return text, "pdfplumber"
        except Exception:  # noqa: BLE001
            pass
        return "", "pdf-text-unavailable"

    if content_type.startswith("image/"):
        available, detail = _ocr_available()
        if not available:
            return "", detail
        try:
            from PIL import Image
            import pytesseract

            image = Image.open(io.BytesIO(blob))
            return pytesseract.image_to_string(image)[:8000], "tesseract"
        except Exception as exc:  # noqa: BLE001
            return "", f"ocr-failed ({type(exc).__name__})"
    return "", "unsupported-type"


def analyse(text: str) -> dict:
    """Pull out the fields an accountant would look for, and say what's missing."""
    gstins = sorted(set(GSTIN_RE.findall(text)))
    amounts = [D(m.replace(",", "")) for m in AMOUNT_RE.findall(text)]
    dates = []
    for d, m, y in DATE_RE.findall(text):
        year = int(y) + (2000 if len(y) == 2 else 0)
        try:
            dates.append(date(year, int(m), int(d)).isoformat())
        except ValueError:
            continue
    invoice_no = None
    found = INVOICE_NO_RE.search(text)
    if found:
        invoice_no = found.group(1)

    largest = max(amounts) if amounts else None
    missing = []
    if not gstins:
        missing.append("GSTIN — not found in the document")
    if not dates:
        missing.append("invoice date — not found")
    if largest is None:
        missing.append("total amount — not found")
    if not invoice_no:
        missing.append("invoice number — not found")

    issues = []
    if len(gstins) > 1:
        issues.append("More than one GSTIN appears — check which is the supplier and which the recipient.")
    if amounts:
        biggest = max(amounts)
        others_total = sum((a for a in amounts if a != biggest), Decimal("0"))
        tax_like = [a for a in amounts if biggest > 0 and Decimal("0.01") <= a / biggest <= Decimal("0.30")]
        if tax_like and abs(sum(tax_like) + (biggest - sum(tax_like)) - biggest) > Decimal("1"):
            pass  # informational only; totals rarely reconcile in OCR text
        if others_total > biggest:
            issues.append("The parts add up to more than the largest figure — the total may be misread.")

    return {
        "gstins": gstins,
        "dates": dates[:5],
        "amounts": [str(q2(a)) for a in sorted(amounts, reverse=True)[:8]],
        "largest_amount": str(q2(largest)) if largest is not None else None,
        "invoice_number": invoice_no,
        "missing": missing,
        "issues": issues,
        "confidence": "extracted" if text else "no-text",
        "summary": (
            f"Read {len(text.split())} words. Found {len(gstins)} GSTIN(s), "
            f"{len(amounts)} amount(s) and {len(dates)} date(s)."
            if text
            else "No readable text layer — the file is stored but not analysed."
        ),
        "needs_ca_review": bool(missing) or not text,
        "next_step": (
            "Confirm the supplier GSTIN and the GST rate before recording this as an expense."
            if text
            else "Install Tesseract for image OCR, or upload a text-based PDF."
        ),
    }


@router.get("", response_model=list[DocumentOut])
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[Document]:
    return list(
        db.scalars(
            select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc()).limit(50)
        )
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(writer),
    db: Session = Depends(get_db),
) -> Document:
    blob = await file.read()
    limit = settings.max_upload_mb * 1024 * 1024
    if len(blob) > limit:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File is larger than {settings.max_upload_mb} MB",
        )
    if not blob:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Empty file")

    text, method = extract_text(blob, file.content_type or "", file.filename or "")
    analysis = analyse(text)
    analysis["extraction_method"] = method

    doc = Document(
        user_id=user.id,
        filename=(file.filename or "upload")[:240],
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(blob),
        status="extracted" if text else "stored",
        text_excerpt=text[:4000] or None,
        extracted=analysis,
    )
    db.add(doc)
    db.flush()
    audit(
        db, user=user, action="create", entity="document", entity_id=doc.id,
        payload={"filename": doc.filename, "method": method, "chars": len(text)},
        ip=client_ip(request),
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    return doc


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    doc_id: str, request: Request, user: User = Depends(writer), db: Session = Depends(get_db)
) -> None:
    doc = db.get(Document, doc_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    audit(db, user=user, action="delete", entity="document", entity_id=doc_id,
          payload={"filename": doc.filename}, ip=client_ip(request))
    db.delete(doc)
    db.commit()
