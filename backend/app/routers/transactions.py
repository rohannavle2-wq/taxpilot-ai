"""Transactions (income/expense) — CRUD, categorisation, summaries, anomalies."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import audit, client_ip, current_user, owned_or_404, writer
from app.engines.categorise import categorise, category_options, detect_unusual
from app.engines.gst import gst_summary
from app.engines.money import D, q2
from app.models import Transaction, User
from app.schemas import CategoriseIn, TransactionIn, TransactionOut

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


def _as_dict(txn: Transaction) -> dict:
    return {
        "id": txn.id,
        "txn_date": txn.txn_date.isoformat(),
        "kind": txn.kind,
        "amount": str(q2(D(txn.amount))),
        "category": txn.category,
        "counterparty": txn.counterparty,
        "gst_rate": str(D(txn.gst_rate)),
        "gst_amount": str(q2(D(txn.gst_amount))),
        "is_interstate": txn.is_interstate,
        "notes": txn.notes,
    }


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    kind: str | None = Query(default=None, pattern="^(income|expense)$"),
    start: date | None = None,
    end: date | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Transaction]:
    stmt = select(Transaction).where(Transaction.user_id == user.id)
    if kind:
        stmt = stmt.where(Transaction.kind == kind)
    if start:
        stmt = stmt.where(Transaction.txn_date >= start)
    if end:
        stmt = stmt.where(Transaction.txn_date <= end)
    stmt = stmt.order_by(Transaction.txn_date.desc(), Transaction.created_at.desc())
    return list(db.scalars(stmt.offset(offset).limit(limit)))


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionIn,
    request: Request,
    user: User = Depends(writer),
    db: Session = Depends(get_db),
) -> Transaction:
    category = payload.category
    auto = None
    if not category:
        auto = categorise(payload.counterparty or payload.notes or "", payload.kind)
        category = auto["category"]

    amount = q2(D(payload.amount))
    rate = D(payload.gst_rate)
    gst_amount = q2(amount * rate / Decimal("100")) if rate > 0 else Decimal("0.00")

    txn = Transaction(
        user_id=user.id,
        txn_date=payload.txn_date,
        kind=payload.kind,
        amount=amount,
        category=category,
        counterparty=payload.counterparty,
        gst_rate=rate,
        gst_amount=gst_amount,
        is_interstate=payload.is_interstate,
        payment_mode=payload.payment_mode,
        notes=payload.notes,
        source="manual",
    )
    db.add(txn)
    db.flush()
    audit(
        db,
        user=user,
        action="create",
        entity="transaction",
        entity_id=txn.id,
        payload={**_as_dict(txn), "auto_category": auto},
        ip=client_ip(request),
    )
    db.commit()
    db.refresh(txn)
    return txn


@router.patch("/{txn_id}", response_model=TransactionOut)
def update_transaction(
    txn_id: str,
    payload: TransactionIn,
    request: Request,
    user: User = Depends(writer),
    db: Session = Depends(get_db),
) -> Transaction:
    txn = owned_or_404(db, Transaction, txn_id, user)
    before = _as_dict(txn)
    txn.txn_date = payload.txn_date
    txn.kind = payload.kind
    txn.amount = q2(D(payload.amount))
    txn.category = payload.category or categorise(payload.notes or "", payload.kind)["category"]
    txn.counterparty = payload.counterparty
    txn.gst_rate = D(payload.gst_rate)
    txn.gst_amount = q2(txn.amount * txn.gst_rate / Decimal("100"))
    txn.is_interstate = payload.is_interstate
    txn.payment_mode = payload.payment_mode
    txn.notes = payload.notes
    audit(
        db, user=user, action="update", entity="transaction", entity_id=txn.id,
        payload={"before": before, "after": _as_dict(txn)}, ip=client_ip(request),
    )
    db.commit()
    db.refresh(txn)
    return txn


@router.delete("/{txn_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    txn_id: str,
    request: Request,
    user: User = Depends(writer),
    db: Session = Depends(get_db),
) -> None:
    txn = owned_or_404(db, Transaction, txn_id, user)
    snapshot = _as_dict(txn)
    db.delete(txn)
    audit(db, user=user, action="delete", entity="transaction", entity_id=txn_id, payload=snapshot, ip=client_ip(request))
    db.commit()


@router.get("/summary")
def summary(
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    start: date | None = None,
    end: date | None = None,
) -> dict:
    stmt = select(Transaction).where(Transaction.user_id == user.id)
    if start:
        stmt = stmt.where(Transaction.txn_date >= start)
    if end:
        stmt = stmt.where(Transaction.txn_date <= end)
    rows = list(db.scalars(stmt))
    data = [_as_dict(r) for r in rows]
    income = sum((D(r["amount"]) for r in data if r["kind"] == "income"), Decimal("0"))
    expenses = sum((D(r["amount"]) for r in data if r["kind"] == "expense"), Decimal("0"))
    by_category: dict[str, Decimal] = {}
    for r in data:
        key = f"{r['kind']}:{r['category']}"
        by_category[key] = by_category.get(key, Decimal("0")) + D(r["amount"])
    return {
        "total_income": str(q2(income)),
        "total_expenses": str(q2(expenses)),
        "net_profit": str(q2(income - expenses)),
        "count": len(data),
        "by_category": {k: str(q2(v)) for k, v in sorted(by_category.items())},
        "gst": gst_summary(data),
    }


@router.post("/categorise")
def categorise_endpoint(payload: CategoriseIn, user: User = Depends(current_user)) -> dict:
    return categorise(payload.description, payload.kind)


@router.get("/categories")
def categories(user: User = Depends(current_user)) -> dict:
    return category_options()


@router.get("/unusual")
def unusual(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(Transaction).where(Transaction.user_id == user.id)).all()
    flagged = detect_unusual([_as_dict(r) for r in rows])
    return {
        "flagged": flagged,
        "count": len(flagged),
        "method": "Median of the same category × 3, minimum 3 entries per category.",
    }
