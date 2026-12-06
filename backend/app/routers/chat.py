"""AI assistant routes. Degrades to an explicit "not configured" state."""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import AINotConfigured, AIError, generate
from app.ai.corpus import document_count
from app.ai.intent import build_calculation, calculation_block
from app.ai.rag import build_context
from app.config import settings
from app.db import get_db
from app.deps import client_ip, current_user
from app.engines.gst import gst_summary
from app.engines.money import D, inr, q2
from app.models import ChatMessage, Transaction, User
from app.schemas import ChatIn, ChatOut
from app.security import rate_limit

router = APIRouter(prefix="/api/chat", tags=["chat"])

NOT_CONFIGURED_MESSAGE = (
    "The AI assistant is not configured on this deployment, so it cannot write "
    "explanations yet. The calculator still works — the numbers below come from "
    "the tax engine, not the model. To enable the assistant, set GEMINI_API_KEY "
    "in the server environment and restart the API."
)


def _snapshot(db: Session, user: User) -> str:
    rows = list(db.scalars(select(Transaction).where(Transaction.user_id == user.id)))
    income = sum((D(r.amount) for r in rows if r.kind == "income"), Decimal("0"))
    expenses = sum((D(r.amount) for r in rows if r.kind == "expense"), Decimal("0"))
    gst = gst_summary(
        [
            {"kind": r.kind, "amount": str(r.amount), "gst_rate": str(r.gst_rate), "gst_amount": str(r.gst_amount)}
            for r in rows
        ]
    )
    return (
        "YOUR RECORDED BOOKS (from the app's own ledger, not the model):\n"
        f"- Financial year: {user.financial_year}\n"
        f"- Business: {user.business_name or 'not set'} · State code {user.state_code}\n"
        f"- Income recorded: Rs {inr(income)}\n"
        f"- Expenses recorded: Rs {inr(expenses)}\n"
        f"- Net profit: Rs {inr(income - expenses)}\n"
        f"- GST collected: Rs {inr(D(gst['output_tax']))} · GST paid on purchases: Rs {inr(D(gst['input_tax_credit']))}"
    )


@router.get("/status")
def chat_status() -> dict:
    return {
        "configured": settings.ai_configured,
        "model": settings.ai_model if settings.ai_configured else None,
        "provider": "Google Gemini",
        "corpus_documents": document_count(),
        "notice": None if settings.ai_configured else NOT_CONFIGURED_MESSAGE,
        "how_to_enable": None if settings.ai_configured else [
            "Create a Gemini API key in Google AI Studio.",
            "Set GEMINI_API_KEY in the backend environment (.env or your host's secret store).",
            "Restart the API process.",
        ],
    }


@router.get("/history")
def history(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    limit: int = 40,
) -> dict:
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    ).all()
    return {
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "citations": m.citations or [],
                "created_at": m.created_at.isoformat(),
            }
            for m in reversed(rows)
        ]
    }


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    for row in db.scalars(select(ChatMessage).where(ChatMessage.user_id == user.id)):
        db.delete(row)
    db.commit()


@router.post("", response_model=ChatOut)
async def chat(
    payload: ChatIn,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> ChatOut:
    rate_limit(f"chat:{user.id}", settings.rate_limit_ai_per_minute)

    # 1. deterministic first — the model only ever explains these numbers.
    calculation, calc_notice = build_calculation(
        payload.message, financial_year=user.financial_year, state_code=user.state_code
    )

    previous = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(payload.history_limit)
    ).all()

    db.add(ChatMessage(user_id=user.id, role="user", content=payload.message))
    db.commit()

    if not settings.ai_configured:
        reply = NOT_CONFIGURED_MESSAGE
        if calc_notice:
            reply = f"{calc_notice}\n\n{reply}"
        db.add(ChatMessage(user_id=user.id, role="assistant", content=reply))
        db.commit()
        return ChatOut(
            ok=True,
            configured=False,
            reply=reply,
            calculation=calculation,
            needs_ca_review=bool(calc_notice) or bool((calculation or {}).get("result", {}).get("needs_ca_review")),
            notice=NOT_CONFIGURED_MESSAGE,
        )

    context, citations = build_context(payload.message, k=3)
    calc_text = calculation_block(calculation)
    history_text = "\n".join(
        f"{'You' if m.role == 'user' else 'Assistant'}: {m.content}" for m in reversed(previous)
    )

    prompt = "\n\n".join(
        part
        for part in [
            f"SOURCES (the only allowed basis for law/rates/deadlines):\n{context}" if context else "",
            _snapshot(db, user),
            f"VERIFIED CALCULATION (quote exactly, do not recompute):\n{calc_text}" if calc_text else "",
            f"ENGINE NOTICE: {calc_notice}" if calc_notice else "",
            f"CONVERSATION SO FAR:\n{history_text}" if history_text else "",
            f"CURRENT QUESTION: {payload.message}",
        ]
        if part
    )

    try:
        answer = await generate(prompt)
    except AINotConfigured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_CONFIGURED_MESSAGE) from None
    except AIError as exc:
        db.add(ChatMessage(user_id=user.id, role="assistant", content=str(exc)))
        db.commit()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc

    db.add(
        ChatMessage(
            user_id=user.id,
            role="assistant",
            content=answer.text,
            citations=citations,
        )
    )
    db.commit()

    return ChatOut(
        ok=True,
        configured=True,
        reply=answer.text,
        citations=citations,
        calculation=calculation,
        needs_ca_review=bool(calc_notice)
        or bool((calculation or {}).get("result", {}).get("needs_ca_review")),
        notice=calc_notice,
    )
