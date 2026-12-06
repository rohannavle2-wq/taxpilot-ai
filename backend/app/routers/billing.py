"""Billing: Stripe TEST-mode only. Never takes a live charge.

States:
  off  -> UI shows "Payments not connected" (labelled, not a dead button)
  test -> creates a Stripe *test* Checkout Session when a key is present
"""
from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, status

from app.config import settings
from app.deps import current_user
from app.models import User

router = APIRouter(prefix="/api/billing", tags=["billing"])
log = logging.getLogger("taxpilot.billing")

PLANS = [
    {
        "id": "starter",
        "name": "Starter",
        "price_inr": "0",
        "interval": "month",
        "features": ["1 business", "50 invoices a month", "GST summary", "Tax estimate"],
    },
    {
        "id": "growth",
        "name": "Growth",
        "price_inr": "799",
        "interval": "month",
        "features": ["Unlimited invoices", "AI accountant", "Document OCR", "Tax planning"],
        "recommended": True,
    },
    {
        "id": "practice",
        "name": "Practice",
        "price_inr": "1999",
        "interval": "month",
        "features": ["5 client businesses", "RBAC roles", "Audit log export", "Priority support"],
    },
]


@router.get("/status")
def billing_status(user: User = Depends(current_user)) -> dict:
    state = settings.billing_state
    return {
        "state": state,
        "mode": settings.stripe_mode,
        "badge": "TEST MODE" if state == "test" else "NOT CONNECTED",
        "live_charges_enabled": False,
        "plans": PLANS,
        "message": (
            "Stripe is running in TEST mode. No card is charged. Use the test card "
            "4242 4242 4242 4242 with any future expiry to walk the flow."
            if state == "test"
            else "Payments are not connected on this deployment. Nothing on this page "
            "can take money. To enable billing, set STRIPE_SECRET_KEY, "
            "STRIPE_PRICE_ID and STRIPE_MODE=test."
        ),
        "current_plan": "starter",
    }


@router.post("/checkout")
async def checkout(plan_id: str, user: User = Depends(current_user)) -> dict:
    if settings.billing_state != "test":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Payments are not connected on this deployment — no charge can be made.",
        )
    if plan_id not in {p["id"] for p in PLANS}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown plan")

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                "https://api.stripe.com/v1/checkout/sessions",
                auth=(settings.stripe_secret_key, ""),
                data={
                    "mode": "subscription",
                    "line_items[0][price]": settings.stripe_price_id,
                    "line_items[0][quantity]": 1,
                    "customer_email": user.email,
                    "success_url": "http://localhost:5173/billing?status=success",
                    "cancel_url": "http://localhost:5173/billing?status=cancelled",
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not reach Stripe. Try again.") from exc

    if response.status_code >= 400:
        log.warning("stripe error %s: %s", response.status_code, response.text[:300])
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Stripe rejected the session. Check the test keys.")

    data = response.json()
    return {"ok": True, "mode": "test", "checkout_url": data.get("url"), "session_id": data.get("id")}
