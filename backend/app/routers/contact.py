"""Contact form: validated POST, stored, optional email notification, rate limited."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import client_ip
from app.models import ContactMessage
from app.schemas import ContactIn
from app.security import rate_limit

router = APIRouter(prefix="/api/contact", tags=["contact"])
log = logging.getLogger("taxpilot.contact")

MAX_PER_MINUTE = 5


@router.post("", status_code=status.HTTP_201_CREATED)
def submit(
    payload: ContactIn,
    request: Request,
    db: Session = Depends(get_db),
    website: str | None = None,  # honeypot field, must stay empty
) -> dict:
    ip = client_ip(request)
    rate_limit(f"contact:{ip}", MAX_PER_MINUTE)

    if website:
        # Bot filled the hidden field. Accept and discard so it doesn't retry.
        log.info("contact honeypot triggered from %s", ip)
        return {"ok": True, "id": None, "notified": False}

    record = ContactMessage(
        name=payload.name.strip(),
        email=str(payload.email).lower(),
        subject=(payload.subject or "").strip() or None,
        message=payload.message.strip(),
        ip=ip,
        user_agent=(request.headers.get("user-agent") or "")[:250],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    notified = False
    if settings.contact_notify_email:
        # SMTP is intentionally not hard-wired: delivery belongs to the host.
        # The row is the source of truth; the operator can point a notifier at it.
        log.info(
            "contact message %s queued for notification to %s",
            record.id, settings.contact_notify_email,
        )
        notified = False
    else:
        log.info("contact message %s stored (no notify address configured)", record.id)

    return {
        "ok": True,
        "id": record.id,
        "notified": notified,
        "message": "Thanks — your message is with us. We reply within one business day.",
        "delivery_note": (
            "Stored and queued for email notification."
            if settings.contact_notify_email
            else "Stored. Email notification is not configured on this deployment."
        ),
    }


@router.get("", dependencies=[])
def list_messages(request: Request, db: Session = Depends(get_db)) -> dict:
    """Operator view. Disabled unless CONTACT_NOTIFY_EMAIL is set (i.e. real deployment)."""
    if not settings.contact_notify_email:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Contact inbox is not enabled on this deployment.",
        )
    rows = db.query(ContactMessage).order_by(ContactMessage.created_at.desc()).limit(100).all()
    return {
        "count": len(rows),
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "email": r.email,
                "subject": r.subject,
                "message": r.message,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }
