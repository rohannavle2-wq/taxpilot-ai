"""Pydantic request/response models. Money arrives as Decimal and is validated."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- auth ---------------------------------------------------------------------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    business_name: str | None = Field(default=None, max_length=160)
    gstin: str | None = Field(default=None, max_length=20)
    state_code: str = Field(default="27", max_length=2)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    role: str
    business_name: str | None
    gstin: str | None
    state_code: str
    financial_year: str
    created_at: datetime


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    business_name: str | None = Field(default=None, max_length=160)
    gstin: str | None = Field(default=None, max_length=20)
    pan: str | None = Field(default=None, max_length=12)
    state_code: str | None = Field(default=None, max_length=2)
    financial_year: str | None = Field(default=None, max_length=10)


# --- transactions --------------------------------------------------------------
class TransactionIn(BaseModel):
    txn_date: date
    kind: Literal["income", "expense"]
    amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    category: str | None = Field(default=None, max_length=60)
    counterparty: str | None = Field(default=None, max_length=160)
    gst_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    is_interstate: bool = False
    payment_mode: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Amount must be greater than zero")
        return v


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    txn_date: date
    kind: str
    amount: Decimal
    category: str
    counterparty: str | None
    gst_rate: Decimal
    gst_amount: Decimal
    is_interstate: bool
    payment_mode: str | None
    notes: str | None
    source: str
    created_at: datetime


class CategoriseIn(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    kind: Literal["income", "expense"]


# --- invoices -------------------------------------------------------------------
class InvoiceItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=240)
    hsn_sac: str | None = Field(default=None, max_length=12)
    quantity: Decimal = Field(default=Decimal("1"), gt=0, max_digits=12, decimal_places=3)
    unit_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    gst_rate: Decimal = Field(default=Decimal("18"), ge=0, le=100)


class InvoiceIn(BaseModel):
    number: str | None = Field(default=None, max_length=40)
    invoice_date: date
    due_date: date | None = None
    client_name: str = Field(min_length=1, max_length=160)
    client_gstin: str | None = Field(default=None, max_length=20)
    client_state_code: str = Field(default="27", max_length=2)
    place_of_supply_state: str | None = Field(default=None, max_length=2)
    is_gst: bool = True
    notes: str | None = Field(default=None, max_length=2000)
    items: list[InvoiceItemIn] = Field(min_length=1)


class InvoiceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    description: str
    hsn_sac: str | None
    quantity: Decimal
    unit_price: Decimal
    gst_rate: Decimal
    taxable_value: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    line_total: Decimal


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    number: str
    invoice_date: date
    due_date: date | None
    client_name: str
    client_gstin: str | None
    client_state_code: str
    place_of_supply_state: str
    is_gst: bool
    subtotal: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total: Decimal
    rounding_adjustment: Decimal
    status: str
    notes: str | None
    created_at: datetime
    items: list[InvoiceItemOut] = []


# --- tax -------------------------------------------------------------------------
class TaxEstimateIn(BaseModel):
    gross_income: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    regime: Literal["new_regime", "old_regime"] = "new_regime"
    salaried: bool = True
    age: int = Field(default=30, ge=18, le=120)
    financial_year: str | None = None
    deductions: dict[str, Decimal] | None = None
    special_rate_income: Decimal = Field(default=Decimal("0"), ge=0)


class TaxCompareIn(BaseModel):
    gross_income: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    salaried: bool = True
    age: int = Field(default=30, ge=18, le=120)
    financial_year: str | None = None
    deductions: dict[str, Decimal] | None = None
    special_rate_income: Decimal = Field(default=Decimal("0"), ge=0)


class GstCalcIn(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    gst_rate: Decimal | None = Field(default=None, ge=0, le=100)
    is_interstate: bool = False
    description: str = ""
    price_includes_gst: bool = False


# --- chat --------------------------------------------------------------------------
class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history_limit: int = Field(default=8, ge=0, le=20)


class Citation(BaseModel):
    title: str
    url: str


class ChatOut(BaseModel):
    ok: bool
    configured: bool
    reply: str | None = None
    citations: list[Citation] = []
    calculation: dict | None = None
    needs_ca_review: bool = False
    notice: str | None = None


# --- contact -------------------------------------------------------------------------
class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    subject: str | None = Field(default=None, max_length=160)
    message: str = Field(min_length=10, max_length=4000)
    consent: bool = True


# --- documents -------------------------------------------------------------------------
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    content_type: str
    size_bytes: int
    status: str
    extracted: dict | None
    created_at: datetime
