"""Money primitives. Everything here is Decimal; no float ever touches a rupee.

Rupee amounts are quantised to 2dp with ROUND_HALF_UP (the convention Indian
invoicing and GST returns use). Rates are Decimal fractions, e.g. 0.18.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext

getcontext().prec = 28

ZERO = Decimal("0.00")
ONE = Decimal("1")
PAISE = Decimal("0.01")
HUNDRED = Decimal("100")


class MoneyError(ValueError):
    """Raised for invalid monetary input — mapped to HTTP 422 by the API."""


def D(value: object) -> Decimal:
    """Coerce to Decimal safely. Floats go through str() to avoid binary noise."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise MoneyError("Boolean is not a valid amount")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("₹", "").strip()
        if cleaned in ("", "-"):
            return ZERO
        try:
            return Decimal(cleaned)
        except InvalidOperation as exc:
            raise MoneyError(f"'{value}' is not a valid amount") from exc
    raise MoneyError(f"Unsupported amount type: {type(value).__name__}")


def q2(value: Decimal) -> Decimal:
    """Quantise to 2 decimal places, half-up."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def round_to_rupee(value: Decimal) -> Decimal:
    """Round to the nearest whole rupee (invoice grand-total rounding)."""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def pct(value: Decimal, rate: Decimal) -> Decimal:
    """value * rate, quantised to 2dp."""
    return q2(value * rate)


def non_negative(name: str, value: Decimal) -> Decimal:
    if value < 0:
        raise MoneyError(f"{name} cannot be negative")
    return value


def pct_label(rate: Decimal) -> str:
    """Format a GST/tax rate for display: 18, 0.25, 5 — never 1.8E+1."""
    value = D(rate)
    if value == value.to_integral_value():
        return str(int(value))
    return format(value.normalize(), "f")


def inr(amount: Decimal) -> str:
    """Format in Indian digit grouping: 12,34,567.89"""
    amount = q2(amount)
    negative = amount < 0
    whole, _, frac = f"{abs(amount):.2f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts) + "," + tail
    return f"{'-' if negative else ''}{whole}.{frac}"


def words_inr(amount: Decimal) -> str:
    """Amount in words, Indian system (used on invoice PDFs)."""
    amount = q2(abs(amount))
    whole = int(amount)
    paise = int((amount - whole) * 100)
    if whole == 0 and paise == 0:
        return "Zero Rupees Only"

    ones = [
        "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen",
    ]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def under_thousand(n: int) -> str:
        out = []
        if n >= 100:
            out.append(f"{ones[n // 100]} Hundred")
            n %= 100
        if n >= 20:
            out.append(tens[n // 10] + (f" {ones[n % 10]}" if n % 10 else ""))
        elif n:
            out.append(ones[n])
        return " ".join(out)

    parts: list[str] = []
    for divisor, label in ((10_000_000, "Crore"), (100_000, "Lakh"), (1_000, "Thousand")):
        if whole >= divisor:
            chunk, whole = divmod(whole, divisor)
            parts.append(f"{under_thousand(chunk)} {label}")
    if whole:
        parts.append(under_thousand(whole))
    text = " ".join(p for p in parts if p) + " Rupees"
    if paise:
        text += f" and {under_thousand(paise)} Paise"
    return text + " Only"
