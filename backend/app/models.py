"""SQLAlchemy models.

Money columns are ``Numeric(14, 2)``; the engine layer always works in
``Decimal`` and quantises to 2dp before persisting or serialising.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.db import Base

MONEY = Numeric(14, 2)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class EncryptedString(TypeDecorator):
    """Transparent Fernet encryption for sensitive identifiers (GSTIN, PAN).

    Values are stored as ``enc:<token>``. Plaintext rows written before the
    column existed still read back correctly.
    """

    impl = Text
    cache_ok = True

    def __init__(self, length: int | None = None):
        # `length` is accepted for readability in the model but deliberately
        # NOT passed to Text: PostgreSQL rejects TEXT(n).
        super().__init__()
        self._fernet: Fernet | None = None

    @property
    def fernet(self) -> Fernet:
        if self._fernet is None:
            self._fernet = Fernet(settings.field_encryption_key.encode())
        return self._fernet

    def process_bind_param(self, value, dialect):
        if value is None or value == "":
            return value
        if isinstance(value, str) and value.startswith("enc:"):
            return value
        token = self.fernet.encrypt(str(value).encode()).decode()
        return "enc:" + token

    def process_result_value(self, value, dialect):
        if value is None or value == "":
            return value
        if isinstance(value, str) and value.startswith("enc:"):
            try:
                return self.fernet.decrypt(value[4:].encode()).decode()
            except InvalidToken:
                return None
        return value


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # RBAC: owner (full), accountant (write ledgers, no settings), viewer (read)
    role: Mapped[str] = mapped_column(String(20), default="owner", nullable=False)
    business_name: Mapped[str | None] = mapped_column(String(160))
    gstin: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    pan: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    state_code: Mapped[str] = mapped_column(String(2), default="27", nullable=False)  # 27 = Maharashtra
    financial_year: Mapped[str] = mapped_column(String(10), default="FY2025-26", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    invoices: Mapped[list["Invoice"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (Index("ix_txn_user_date", "user_id", "txn_date"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    txn_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # income | expense
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)  # net of GST
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    counterparty: Mapped[str | None] = mapped_column(String(160))
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    gst_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    is_interstate: Mapped[bool] = mapped_column(Boolean, default=False)
    payment_mode: Mapped[str | None] = mapped_column(String(30))
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="manual")  # manual | ocr | ai
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    user: Mapped[User] = relationship(back_populates="transactions")


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("user_id", "number", name="uq_invoice_user_number"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    number: Mapped[str] = mapped_column(String(40), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    client_name: Mapped[str] = mapped_column(String(160), nullable=False)
    client_gstin: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    client_state_code: Mapped[str] = mapped_column(String(2), default="27", nullable=False)
    place_of_supply_state: Mapped[str] = mapped_column(String(2), default="27", nullable=False)
    is_gst: Mapped[bool] = mapped_column(Boolean, default=True)
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    cgst: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    sgst: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    igst: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    total: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    rounding_adjustment: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft|sent|paid|overdue
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user: Mapped[User] = relationship(back_populates="invoices")
    items: Mapped[list["InvoiceItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", order_by="InvoiceItem.position"
    )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    hsn_sac: Mapped[str | None] = mapped_column(String(12))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1"))
    unit_price: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("18"))
    taxable_value: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    cgst: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    sgst: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    igst: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))
    line_total: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0.00"))

    invoice: Mapped[Invoice] = relationship(back_populates="items")


class AuditLog(Base):
    """Written on every financial create/update. Append-only."""

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_email: Mapped[str | None] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(40), nullable=False)  # create|update|delete|login
    entity: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(32))
    payload: Mapped[dict | None] = mapped_column(JSON)
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="stored")  # stored|extracted|failed
    text_excerpt: Mapped[str | None] = mapped_column(Text)
    extracted: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
