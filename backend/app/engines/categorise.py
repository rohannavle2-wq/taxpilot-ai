"""Deterministic auto-categorisation for income/expense entries.

Rule-based on purpose: every suggestion can be explained ("matched 'uber' ->
Travel"), which is what the accountant chat needs in order to be trustworthy.
No model call, no drift between environments.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from app.engines.money import D, q2


@dataclass(frozen=True)
class Rule:
    category: str
    keywords: tuple[str, ...]
    kind: str  # income | expense | both


EXPENSE_RULES: tuple[Rule, ...] = (
    Rule("Rent", ("rent", "lease", "landlord", "premises"), "expense"),
    Rule("Salaries", ("salary", "salaries", "payroll", "stipend", "wages", "bonus"), "expense"),
    Rule("Software & subscriptions", ("aws", "azure", "gcp", "google cloud", "github", "slack", "notion", "figma", "adobe", "subscription", "saas", "licence", "license", "vercel", "openai", "zoho"), "expense"),
    Rule("Travel", ("uber", "ola", "flight", "airline", "indigo", "train", "irctc", "taxi", "cab", "hotel", "makemytrip", "travel"), "expense"),
    Rule("Marketing", ("adwords", "google ads", "meta ads", "facebook ads", "linkedin ads", "campaign", "marketing", "seo", "influencer"), "expense"),
    Rule("Professional fees", ("ca ", "chartered accountant", "legal", "advocate", "consultant", "audit fee", "notary"), "expense"),
    Rule("Utilities", ("electricity", "water bill", "internet", "broadband", "jio", "airtel", "vi ", "gas bill", "utility"), "expense"),
    Rule("Office supplies", ("stationery", "printer", "paper", "amazon", "staples", "supplies", "furniture"), "expense"),
    Rule("Bank charges", ("bank charge", "processing fee", "neft", "imps", "rtgs", "penalty", "interest on od"), "expense"),
    Rule("GST payment", ("gst payment", "gst challan", "cgst", "sgst", "igst payment"), "expense"),
    Rule("TDS payment", ("tds", "tax deducted"), "expense"),
    Rule("Meals & entertainment", ("swiggy", "zomato", "restaurant", "cafe", "meal", "client dinner", "catering"), "expense"),
    Rule("Insurance", ("insurance", "premium", "policy"), "expense"),
    Rule("Repairs & maintenance", ("repair", "maintenance", "service charge", "amc"), "expense"),
)

INCOME_RULES: tuple[Rule, ...] = (
    Rule("Services", ("consulting", "consultancy", "advisory", "retainer", "service fee", "project fee"), "income"),
    Rule("Sales", ("invoice", "sale", "order", "product", "goods", "shopify", "razorpay"), "income"),
    Rule("Interest", ("interest received", "fd interest", "savings interest", "interest income"), "income"),
    Rule("Refunds", ("refund", "reimbursement", "cashback"), "income"),
)

UNCATEGORISED_EXPENSE = "Uncategorised"
UNCATEGORISED_INCOME = "Other income"


def categorise(description: str, kind: str) -> dict:
    haystack = f" {(description or '').lower()} "
    rules = INCOME_RULES if kind == "income" else EXPENSE_RULES
    for rule in rules:
        for keyword in rule.keywords:
            if keyword in haystack:
                return {
                    "category": rule.category,
                    "matched_keyword": keyword,
                    "confidence": "rule",
                    "explanation": f"Matched “{keyword}” in the description → {rule.category}.",
                }
    return {
        "category": UNCATEGORISED_INCOME if kind == "income" else UNCATEGORISED_EXPENSE,
        "matched_keyword": None,
        "confidence": "none",
        "explanation": "No rule matched — pick a category so reports stay accurate.",
    }


def category_options() -> dict:
    return {
        "expense": sorted({r.category for r in EXPENSE_RULES} | {UNCATEGORISED_EXPENSE}),
        "income": sorted({r.category for r in INCOME_RULES} | {UNCATEGORISED_INCOME}),
    }


def detect_unusual(transactions: list[dict], *, factor: Decimal = Decimal("3")) -> list[dict]:
    """Flag expenses far above the norm for their category.

    Uses the median (robust to the very outlier it is hunting). Needs at least
    3 entries in a category before it will call anything unusual.
    """
    buckets: dict[str, list[dict]] = {}
    for row in transactions:
        if row.get("kind") != "expense":
            continue
        buckets.setdefault(row.get("category") or UNCATEGORISED_EXPENSE, []).append(row)

    flagged: list[dict] = []
    for category, rows in buckets.items():
        if len(rows) < 3:
            continue
        amounts = [D(r.get("amount", 0)) for r in rows]
        mid = Decimal(str(median([float(a) for a in amounts])))
        if mid <= 0:
            continue
        for row in rows:
            amount = D(row.get("amount", 0))
            if amount >= mid * factor:
                flagged.append(
                    {
                        "transaction_id": row.get("id"),
                        "category": category,
                        "amount": str(q2(amount)),
                        "category_median": str(q2(mid)),
                        "ratio": str(q2(amount / mid)),
                        "reason": (
                            f"{q2(amount / mid)}× the median {category} expense "
                            f"(₹{q2(mid):,}). Check it is not a duplicate, a "
                            "capital purchase, or a mis-keyed amount."
                        ),
                    }
                )
    return sorted(flagged, key=lambda f: D(f["ratio"]), reverse=True)
