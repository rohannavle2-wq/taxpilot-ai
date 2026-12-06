"""Meta / health / capability map. The frontend uses this to decide what to
render as live versus "not connected yet" — the source of truth for honesty
about what works on this deployment."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.corpus import document_count
from app.ai.rag import retriever
from app.config import settings
from app.db import get_db
from app.deps import current_user
from app.engines.money import D, q2
from app.models import AuditLog, Invoice, Transaction, User
from app.routers.documents import _ocr_available
from app.rules import available_financial_years, gst_rules

router = APIRouter(prefix="/api/meta", tags=["meta"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(select(1))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    ocr_ok, ocr_detail = _ocr_available()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unreachable",
        "database_engine": "postgresql" if settings.database_url.startswith("postgres") else "sqlite",
        "ai_configured": settings.ai_configured,
        "ocr": ocr_ok,
        "ocr_detail": ocr_detail,
        "environment": settings.env,
    }


@router.get("/capabilities")
def capabilities() -> dict:
    """Per-feature state, so the UI never shows a dead control silently."""
    ocr_ok, ocr_detail = _ocr_available()
    ai = settings.ai_configured
    return {
        "features": [
            {"id": "dashboard", "label": "Dashboard", "state": "live"},
            {"id": "transactions", "label": "Income & expenses", "state": "live"},
            {"id": "invoices", "label": "GST invoices + PDF", "state": "live"},
            {"id": "reports", "label": "Financial reports + PDF", "state": "live"},
            {"id": "tax_calculator", "label": "Income tax calculator", "state": "live"},
            {"id": "gst_calculator", "label": "GST calculator", "state": "live"},
            {"id": "regime_compare", "label": "Regime comparison", "state": "live"},
            {"id": "documents", "label": "Document upload & analysis",
             "state": "live" if ocr_ok else "partial",
             "note": None if ocr_ok else f"PDF text works; image OCR needs Tesseract ({ocr_detail})."},
            {"id": "ai_chat", "label": "AI accountant chat",
             "state": "live" if ai else "not_configured",
             "note": None if ai else "Needs GEMINI_API_KEY on the server."},
            {"id": "payments", "label": "Payments (Stripe, test mode)",
             "state": settings.billing_state if settings.billing_state == "test" else "not_configured",
             "note": None if settings.billing_state == "test"
                     else "Set STRIPE_MODE=test and STRIPE_SECRET_KEY to walk the test flow."},
            {"id": "email", "label": "Email notifications",
             "state": "not_configured" if not settings.contact_notify_email else "live"},
            {"id": "ga4", "label": "Analytics (GA4)", "state": "not_configured",
             "note": "Set VITE_GA_MEASUREMENT_ID at build time to enable consent-gated analytics."},
        ],
        "rules": {
            "income_tax_years": available_financial_years(),
            "gst_version": gst_rules().get("version"),
            "corpus_documents": document_count(),
            "retrieval": "TF-IDF cosine, in-process",
        },
    }


@router.get("/audit")
def audit_trail(
    user: User = Depends(current_user), db: Session = Depends(get_db), limit: int = 50
) -> dict:
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.user_id == user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 200))
    ).all()
    return {
        "count": len(rows),
        "items": [
            {
                "id": r.id,
                "action": r.action,
                "entity": r.entity,
                "entity_id": r.entity_id,
                "payload": r.payload,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "note": "Append-only. Every financial create, update and delete is recorded.",
    }


@router.get("/usage")
def usage(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    txn_count = db.scalar(select(func.count(Transaction.id)).where(Transaction.user_id == user.id)) or 0
    inv_count = db.scalar(select(func.count(Invoice.id)).where(Invoice.user_id == user.id)) or 0
    billed = db.scalar(
        select(func.coalesce(func.sum(Invoice.total), 0)).where(Invoice.user_id == user.id)
    )
    return {
        "transactions": txn_count,
        "invoices": inv_count,
        "invoiced_total": str(q2(D(billed))),
        "plan": "starter",
    }
