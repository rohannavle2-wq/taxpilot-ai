"""Seed a realistic Indian demo workspace.

Figures are plausible for a Pune-based consulting practice: monthly retainers,
salary and rent outgoings, software subscriptions, GST-able invoices. They are
sample data — clearly labelled DEMO in the UI — and are never presented as real
tax advice.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.gst import compute_invoice
from app.models import Invoice, InvoiceItem, Transaction, User
from app.security import hash_password

DEMO_EMAIL = "demo@taxpilot.ai"
DEMO_PASSWORD = "TaxPilotDemo2026"

# (month, day, kind, amount, category, counterparty, gst_rate, notes)
SEED_ROWS: list[tuple[int, int, str, str, str, str, str, str | None]] = [
    (4, 3, "income", "185000", "Services", "Meridian Systems Pvt Ltd", "18", "April retainer"),
    (4, 8, "expense", "48000", "Salaries", "Payroll — April", "0", None),
    (4, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (4, 15, "expense", "4200", "Software & subscriptions", "GitHub", "18", "Team plan"),
    (4, 22, "expense", "8900", "Travel", "IndiGo", "5", "Client visit, Bengaluru"),
    (5, 4, "income", "185000", "Services", "Meridian Systems Pvt Ltd", "18", "May retainer"),
    (5, 12, "income", "96000", "Consulting", "Kaveri Retail LLP", "18", "Process audit"),
    (5, 8, "expense", "48000", "Salaries", "Payroll — May", "0", None),
    (5, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (5, 18, "expense", "15900", "Software & subscriptions", "Amazon Web Services", "18", "Cloud hosting"),
    (5, 27, "expense", "3100", "Meals & entertainment", "Swiggy", "5", "Team lunch"),
    (6, 3, "income", "185000", "Services", "Meridian Systems Pvt Ltd", "18", "June retainer"),
    (6, 9, "expense", "48000", "Salaries", "Payroll — June", "0", None),
    (6, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (6, 14, "expense", "24000", "Professional fees", "Mehta & Associates, Chartered Accountants", "18", "Quarterly GST filing"),
    (6, 21, "expense", "7400", "Utilities", "Airtel Broadband", "18", "Office internet"),
    (7, 5, "income", "210000", "Services", "Meridian Systems Pvt Ltd", "18", "July retainer + scope"),
    (7, 8, "expense", "52000", "Salaries", "Payroll — July", "0", "Increment cycle"),
    (7, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (7, 16, "expense", "32500", "Marketing", "Google Ads", "18", "Search campaign"),
    (7, 29, "expense", "5600", "Office supplies", "Amazon", "18", "Monitors and cables"),
    (8, 4, "income", "210000", "Services", "Meridian Systems Pvt Ltd", "18", "August retainer"),
    (8, 11, "income", "125000", "Consulting", "Bluewave Fintech", "18", "Product discovery"),
    (8, 8, "expense", "52000", "Salaries", "Payroll — August", "0", None),
    (8, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (8, 19, "expense", "18900", "Software & subscriptions", "Figma", "18", "Design seats"),
    (9, 3, "income", "210000", "Services", "Meridian Systems Pvt Ltd", "18", "September retainer"),
    (9, 8, "expense", "52000", "Salaries", "Payroll — September", "0", None),
    (9, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (9, 24, "expense", "128000", "Repairs & maintenance", "Vista Interiors", "18", "Cabin partition work"),
    (10, 6, "income", "235000", "Services", "Meridian Systems Pvt Ltd", "18", "October retainer + on-call"),
    (10, 8, "expense", "56000", "Salaries", "Payroll — October", "0", None),
    (10, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (10, 15, "expense", "8900", "Travel", "IRCTC", "5", "Client workshop, Hyderabad"),
    (10, 28, "expense", "4200", "Bank charges", "HDFC Bank", "0", "Processing fee"),
    (11, 4, "income", "235000", "Services", "Meridian Systems Pvt Ltd", "18", "November retainer"),
    (11, 12, "income", "148000", "Consulting", "Kaveri Retail LLP", "18", "Automation rollout"),
    (11, 8, "expense", "56000", "Salaries", "Payroll — November", "0", None),
    (11, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (11, 20, "expense", "21500", "Insurance", "ICICI Lombard", "18", "Professional indemnity"),
    (12, 3, "income", "235000", "Services", "Meridian Systems Pvt Ltd", "18", "December retainer"),
    (12, 8, "expense", "56000", "Salaries", "Payroll — December", "0", None),
    (12, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (12, 18, "expense", "8400", "Meals & entertainment", "Zomato", "5", "Client dinner"),
    (1, 6, "income", "240000", "Services", "Meridian Systems Pvt Ltd", "18", "January retainer"),
    (1, 8, "expense", "56000", "Salaries", "Payroll — January", "0", None),
    (1, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (1, 22, "expense", "16400", "Software & subscriptions", "Amazon Web Services", "18", "Cloud hosting"),
    (2, 4, "income", "240000", "Services", "Meridian Systems Pvt Ltd", "18", "February retainer"),
    (2, 10, "expense", "56000", "Salaries", "Payroll — February", "0", None),
    (2, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (2, 17, "expense", "38000", "Marketing", "LinkedIn Ads", "18", "Lead generation"),
    (3, 3, "income", "240000", "Services", "Meridian Systems Pvt Ltd", "18", "March retainer"),
    (3, 10, "expense", "56000", "Salaries", "Payroll — March", "0", None),
    (3, 10, "expense", "65000", "Rent", "Lodha Business Park", "18", "Office rent"),
    (3, 25, "expense", "195000", "Professional fees", "Mehta & Associates, Chartered Accountants", "18", "Annual accounts and audit"),
    (3, 28, "expense", "45000", "Office supplies", "Featherlite", "18", "Workstation chairs"),
]

INVOICES = [
    ("INV-2025-041", date(2025, 4, 3), "Meridian Systems Pvt Ltd", "27AAPFU0939F1ZV", "27", "paid",
     [("Retainer — April 2025, platform advisory", "9983", 1, 185000, 18)]),
    ("INV-2025-052", date(2025, 8, 11), "Bluewave Fintech", "29AABCU9603R1ZM", "29", "paid",
     [("Product discovery sprint", "998314", 1, 125000, 18)]),
    ("INV-2025-061", date(2025, 11, 12), "Kaveri Retail LLP", "27AACCK1234M1Z5", "27", "sent",
     [("Automation rollout — phase 1", "998314", 1, 148000, 18),
      ("On-site training, 2 days", "998314", 2, 18000, 18)]),
    ("INV-2026-003", date(2026, 1, 6), "Meridian Systems Pvt Ltd", "27AAPFU0939F1ZV", "27", "sent",
     [("Retainer — January 2026", "9983", 1, 240000, 18)]),
    ("INV-2026-007", date(2026, 3, 16), "Sunrise Foods", None, "27", "draft",
     [("Inventory process review", "9983", 1, 68000, 18),
      ("Monthly support", "9983", 3, 12000, 18)]),
]


def _demo_user(db: Session) -> User | None:
    return db.scalar(select(User).where(User.email == DEMO_EMAIL))


def ensure_demo_user(db: Session) -> User:
    user = _demo_user(db)
    if user:
        return user

    user = User(
        email=DEMO_EMAIL,
        password_hash=hash_password(DEMO_PASSWORD),
        full_name="Rohan Navle",
        role="owner",
        business_name="Navle Consulting",
        gstin="27AAPFU0939F1ZV",
        pan="AAPFU0939F",
        state_code="27",
        financial_year="FY2025-26",
    )
    db.add(user)
    db.flush()
    _seed_transactions(db, user)
    _seed_invoices(db, user)
    db.commit()
    db.refresh(user)
    return user


def _fy_date(month: int, day: int) -> date:
    """Map (month, day) onto FY2025-26: Apr..Dec 2025, Jan..Mar 2026."""
    year = 2025 if month >= 4 else 2026
    return date(year, month, day)


def _seed_transactions(db: Session, user: User) -> None:
    for month, day, kind, amount, category, counterparty, rate, notes in SEED_ROWS:
        value = Decimal(amount)
        gst_rate = Decimal(rate)
        db.add(
            Transaction(
                user_id=user.id,
                txn_date=_fy_date(month, day),
                kind=kind,
                amount=value,
                category=category,
                counterparty=counterparty,
                gst_rate=gst_rate,
                gst_amount=(value * gst_rate / Decimal("100")).quantize(Decimal("0.01")),
                is_interstate=False,
                payment_mode="UPI" if value < 20000 else "NEFT",
                notes=notes,
                source="manual",
            )
        )


def _seed_invoices(db: Session, user: User) -> None:
    for number, when, client, gstin, state, status, items in INVOICES:
        interstate = state != user.state_code
        lines = [
            {"description": d, "hsn_sac": h, "quantity": Decimal(str(q)),
             "unit_price": Decimal(str(p)), "gst_rate": Decimal(str(r))}
            for d, h, q, p, r in items
        ]
        result = compute_invoice(lines, is_interstate=interstate, on=when)
        invoice = Invoice(
            user_id=user.id,
            number=number,
            invoice_date=when,
            due_date=when + timedelta(days=15),
            client_name=client,
            client_gstin=gstin,
            client_state_code=state,
            place_of_supply_state=state,
            is_gst=True,
            subtotal=result.taxable_value,
            cgst=result.cgst,
            sgst=result.sgst,
            igst=result.igst,
            total=result.rounded_total,
            rounding_adjustment=result.rounding_adjustment,
            status=status,
            notes="Payment due within 15 days.",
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


def seed_cli() -> None:
    from app.db import Base, SessionLocal, engine

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        user = ensure_demo_user(db)
        print(f"Seeded demo user {user.email} ({user.id})")


if __name__ == "__main__":
    seed_cli()
