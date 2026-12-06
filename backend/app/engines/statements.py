"""Financial statements derived deterministically from recorded transactions.

Scope note (surfaced in the UI): these are *management* statements assembled
from ledger entries, not a statutory audit. Fixed assets, loans, and opening
balances must be entered as explicit adjustment rows; the engine says which
line items it could not derive instead of pretending the sheet balances.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from app.engines.money import D, ZERO, q2

INCOME_CATEGORY_ORDER = ["Sales", "Services", "Consulting", "Interest", "Other income"]


def _period_filter(rows: list[dict], start: date | None, end: date | None) -> list[dict]:
    out = []
    for row in rows:
        when = row.get("txn_date") or row.get("date")
        if isinstance(when, str):
            when = date.fromisoformat(when[:10])
        if start and when and when < start:
            continue
        if end and when and when > end:
            continue
        out.append(row)
    return out


def profit_and_loss(transactions: list[dict], *, start: date | None = None, end: date | None = None) -> dict:
    rows = _period_filter(transactions, start, end)
    revenue: dict[str, Decimal] = defaultdict(lambda: ZERO)
    expenses: dict[str, Decimal] = defaultdict(lambda: ZERO)

    for row in rows:
        amount = D(row.get("amount", 0))
        if row.get("kind") == "income":
            revenue[row.get("category") or "Other income"] += amount
        else:
            expenses[row.get("category") or "Uncategorised"] += amount

    total_revenue = sum(revenue.values(), ZERO)
    total_expenses = sum(expenses.values(), ZERO)
    gross_profit = total_revenue
    net_profit = total_revenue - total_expenses
    margin = q2(net_profit / total_revenue * 100) if total_revenue > 0 else ZERO

    def rows_of(bucket: dict[str, Decimal]) -> list[dict]:
        items = sorted(bucket.items(), key=lambda kv: kv[1], reverse=True)
        return [
            {
                "label": label,
                "amount": str(q2(amount)),
                "share_percent": str(q2(amount / sum(bucket.values(), ZERO) * 100))
                if sum(bucket.values(), ZERO) > 0
                else "0",
            }
            for label, amount in items
        ]

    return {
        "period": {"start": start.isoformat() if start else None, "end": end.isoformat() if end else None},
        "revenue": {"total": str(q2(total_revenue)), "lines": rows_of(revenue)},
        "expenses": {"total": str(q2(total_expenses)), "lines": rows_of(expenses)},
        "gross_profit": str(q2(gross_profit)),
        "net_profit": str(q2(net_profit)),
        "net_margin_percent": str(margin),
        "transaction_count": len(rows),
        "notes": [
            "Revenue and expenses are shown net of GST — GST is not your income.",
            "Depreciation, stock valuation and statutory adjustments are not applied here.",
        ],
    }


def balance_sheet(
    transactions: list[dict],
    *,
    receivables: Decimal = ZERO,
    gst_payable: Decimal = ZERO,
    opening_cash: Decimal = ZERO,
    as_of: date | None = None,
) -> dict:
    rows = _period_filter(transactions, None, as_of)
    income = sum((D(r.get("amount", 0)) for r in rows if r.get("kind") == "income"), ZERO)
    expenses = sum((D(r.get("amount", 0)) for r in rows if r.get("kind") == "expense"), ZERO)
    cash = opening_cash + income - expenses

    retained = income - expenses
    assets = [
        {"label": "Cash and bank", "amount": str(q2(cash)), "derived": True},
        {"label": "Accounts receivable (unpaid invoices)", "amount": str(q2(D(receivables))), "derived": True},
    ]
    liabilities = [
        {"label": "GST payable (net)", "amount": str(q2(max(ZERO, D(gst_payable)))), "derived": True},
    ]
    equity = [
        {"label": "Retained earnings (cumulative net profit)", "amount": str(q2(retained)), "derived": True},
    ]

    total_assets = sum((D(a["amount"]) for a in assets), ZERO)
    total_liabilities = sum((D(l["amount"]) for l in liabilities), ZERO)
    total_equity = sum((D(e["amount"]) for e in equity), ZERO)
    difference = total_assets - (total_liabilities + total_equity)

    return {
        "as_of": (as_of or date.today()).isoformat(),
        "assets": {"lines": assets, "total": str(q2(total_assets))},
        "liabilities": {"lines": liabilities, "total": str(q2(total_liabilities))},
        "equity": {"lines": equity, "total": str(q2(total_equity))},
        "difference": str(q2(difference)),
        "balances": abs(difference) < Decimal("1.00"),
        "notes": [
            "Derived from ledger entries only. Fixed assets, loans and capital "
            "introduced are not inferred — add them as adjustments to balance the sheet.",
            "Receivables come from unpaid invoices; payables from unpaid expenses are not tracked yet.",
        ],
        "needs_ca_review": abs(difference) >= Decimal("1.00"),
    }


def cash_flow(transactions: list[dict], *, start: date | None = None, end: date | None = None) -> dict:
    rows = _period_filter(transactions, start, end)
    by_month: dict[str, dict[str, Decimal]] = {}

    for row in rows:
        when = row.get("txn_date") or row.get("date")
        if isinstance(when, str):
            when = date.fromisoformat(when[:10])
        if not when:
            continue
        key = when.strftime("%Y-%m")
        bucket = by_month.setdefault(key, {"inflow": ZERO, "outflow": ZERO})
        amount = D(row.get("amount", 0))
        if row.get("kind") == "income":
            bucket["inflow"] += amount
        else:
            bucket["outflow"] += amount

    series = []
    for key in sorted(by_month):
        inflow = by_month[key]["inflow"]
        outflow = by_month[key]["outflow"]
        series.append(
            {
                "month": key,
                "inflow": str(q2(inflow)),
                "outflow": str(q2(outflow)),
                "net": str(q2(inflow - outflow)),
            }
        )

    total_in = sum((D(s["inflow"]) for s in series), ZERO)
    total_out = sum((D(s["outflow"]) for s in series), ZERO)
    return {
        "series": series,
        "total_inflow": str(q2(total_in)),
        "total_outflow": str(q2(total_out)),
        "net_cash_flow": str(q2(total_in - total_out)),
        "opening_balance_basis": "Recorded ledger entries only",
    }


def monthly_overview(transactions: list[dict], *, months: int = 12) -> list[dict]:
    """Income vs expense per month, newest last — feeds the dashboard chart."""
    rows = cash_flow(transactions)
    series = rows["series"][-months:]
    return [
        {
            "month": s["month"],
            "income": float(s["inflow"]),
            "expenses": float(s["outflow"]),
            "profit": float(s["net"]),
        }
        for s in series
    ]


def dashboard_kpis(
    transactions: list[dict],
    *,
    estimated_tax: Decimal | None = None,
    gst_output: Decimal = ZERO,
    gst_itc: Decimal = ZERO,
) -> dict:
    income = sum((D(r.get("amount", 0)) for r in transactions if r.get("kind") == "income"), ZERO)
    expenses = sum((D(r.get("amount", 0)) for r in transactions if r.get("kind") == "expense"), ZERO)
    net = income - expenses
    return {
        "total_income": str(q2(income)),
        "total_expenses": str(q2(expenses)),
        "net_profit": str(q2(net)),
        "estimated_tax": str(q2(estimated_tax)) if estimated_tax is not None else None,
        "estimated_tax_status": "estimate" if estimated_tax is not None else "needs_ca_review",
        "gst_output": str(q2(D(gst_output))),
        "gst_itc": str(q2(D(gst_itc))),
        "gst_net": str(q2(D(gst_output) - D(gst_itc))),
        "transaction_count": len(transactions),
    }
