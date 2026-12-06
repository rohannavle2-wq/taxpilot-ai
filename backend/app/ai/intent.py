"""Turn a natural-language question into a *deterministic* engine call.

This is the bridge that satisfies the core rule: the model never does money
math. When the question contains enough to compute, we compute here, pass the
result to the model as ground truth, and the model's only job is to explain it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from app.engines.gst import InvalidGstRate, single_transaction_gst
from app.engines.income_tax import compute_income_tax
from app.rules import RulesNotVerifiedError

AMOUNT_RE = re.compile(
    r"(?:rs\.?|₹|inr)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(lakh|lakhs|lac|lacs|crore|cr|k)?",
    re.IGNORECASE,
)
MULTIPLIERS = {
    "lakh": Decimal("100000"),
    "lakhs": Decimal("100000"),
    "lac": Decimal("100000"),
    "lacs": Decimal("100000"),
    "crore": Decimal("10000000"),
    "cr": Decimal("10000000"),
    "k": Decimal("1000"),
}

TAX_WORDS = ("income tax", "tax liability", "how much tax", "tax on", "tax for", "slab", "regime", "80c", "deduction")
GST_WORDS = ("gst", "cgst", "sgst", "igst", "input tax credit", "itc")


@dataclass
class Detected:
    kind: str          # income_tax | gst | none
    amount: Decimal | None
    raw: str


def extract_amount(text: str) -> Decimal | None:
    for match in AMOUNT_RE.finditer(text):
        digits = match.group(1).replace(",", "")
        try:
            value = Decimal(digits)
        except Exception:  # noqa: BLE001 - malformed number, keep looking
            continue
        suffix = (match.group(2) or "").lower()
        value = value * MULTIPLIERS.get(suffix, Decimal("1"))
        if value >= 1000:  # ignore years, percentages, small counts
            return value
    return None


def detect(text: str) -> Detected:
    lower = text.lower()
    amount = extract_amount(text)
    if any(word in lower for word in GST_WORDS) and amount:
        return Detected("gst", amount, text)
    if any(word in lower for word in TAX_WORDS) and amount:
        return Detected("income_tax", amount, text)
    return Detected("none", amount, text)


def _is_interstate(text: str) -> bool:
    lower = text.lower()
    return any(word in lower for word in ("inter-state", "interstate", "other state", "igst"))


def _rate_from_text(text: str) -> Decimal | None:
    match = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", text)
    if match:
        return Decimal(match.group(1))
    return None


def build_calculation(
    text: str,
    *,
    financial_year: str,
    state_code: str,
) -> tuple[dict | None, str | None]:
    """Return (calculation payload, notice). Never raises for user input."""
    found = detect(text)
    if found.kind == "gst" and found.amount is not None:
        try:
            result = single_transaction_gst(
                amount=found.amount,
                gst_rate=_rate_from_text(text),
                is_interstate=_is_interstate(text),
                description=text,
            )
            return (
                {
                    "engine": "gst",
                    "title": "GST on the transaction you described",
                    "inputs": {"amount": str(found.amount), "is_interstate": _is_interstate(text)},
                    "result": result,
                },
                None,
            )
        except InvalidGstRate as exc:
            return None, str(exc)

    if found.kind == "income_tax" and found.amount is not None:
        regime = "old_regime" if "old regime" in text.lower() else "new_regime"
        try:
            result = compute_income_tax(
                financial_year=financial_year,
                gross_income=found.amount,
                regime=regime,
                salaried=("salary" in text.lower() or "salaried" in text.lower() or "ctc" in text.lower()),
            )
            return (
                {
                    "engine": "income_tax",
                    "title": f"Income tax estimate, {financial_year} ({result['regime_label']})",
                    "inputs": {"gross_income": str(found.amount), "regime": regime},
                    "result": result,
                },
                None,
            )
        except RulesNotVerifiedError as exc:
            return None, (
                f"{exc.financial_year} tax rules are not verified against an official "
                "source yet, so I won't produce a number. This needs CA review."
            )
        except ValueError as exc:
            return None, str(exc)

    return None, None


def calculation_block(calculation: dict | None) -> str:
    """Render the engine output as text the model must quote verbatim."""
    if not calculation:
        return ""
    result = calculation["result"]
    if calculation["engine"] == "income_tax":
        lines = [
            f"FINANCIAL YEAR: {result.get('financial_year')}",
            f"REGIME: {result.get('regime_label')}",
            f"Gross income: Rs {result['gross_income']}",
        ]
        for step in result.get("steps", []):
            lines.append(f"- {step['label']}: Rs {step['amount']} ({step.get('detail', '')})")
        lines.append(f"TOTAL TAX: Rs {result['total_tax']}")
        lines.append(f"Effective rate: {result['effective_rate_percent']} percent")
        if result.get("needs_ca_review"):
            lines.append("ENGINE FLAG: needs CA review — say so explicitly.")
        return "\n".join(lines)
    if calculation["engine"] == "gst":
        return "\n".join(
            [
                f"Supply type: {result['supply_type']}",
                f"Taxable value: Rs {result['taxable_value']}",
                f"GST rate: {result['gst_rate']} percent",
                f"CGST: Rs {result['cgst']}",
                f"SGST: Rs {result['sgst']}",
                f"IGST: Rs {result['igst']}",
                f"Total tax: Rs {result['total_tax']}",
                f"Total: Rs {result['total']}",
                *([f"ENGINE FLAG: {w}" for w in result.get("warnings", [])]),
            ]
        )
    return ""
