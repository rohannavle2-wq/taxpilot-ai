"""GST engine — deterministic. Exact for any rate supplied; no rate is invented.

Two responsibilities kept strictly apart:
  1. arithmetic (split, inclusive/exclusive, ITC, reverse charge) — always exact;
  2. rate *selection* — never guessed. A rate must be supplied (by the user or
     a confirmed invoice line), or it comes from the advisory HSN map, in which
     case the result is tagged `needs_ca_review` and the caller must not issue
     a tax invoice from it without confirmation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.engines.money import D, ZERO, MoneyError, non_negative, pct, q2, round_to_rupee
from app.rules import gst_allowed_rates, gst_source_for, suggest_gst_rate


@dataclass
class GstLine:
    description: str
    quantity: Decimal
    unit_price: Decimal
    gst_rate: Decimal
    hsn_sac: str | None = None


@dataclass
class GstLineResult:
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


@dataclass
class GstResult:
    taxable_value: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total_tax: Decimal
    gross_total: Decimal
    rounding_adjustment: Decimal
    rounded_total: Decimal
    is_interstate: bool
    lines: list[GstLineResult] = field(default_factory=list)
    rate_source: dict | None = None
    warnings: list[str] = field(default_factory=list)
    needs_ca_review: bool = False


class InvalidGstRate(MoneyError):
    pass


def _check_rate(rate: Decimal, on: date | None, warnings: list[str]) -> None:
    allowed = gst_allowed_rates(on)
    if rate not in allowed:
        shown = ", ".join(f"{r.normalize()}%" for r in allowed)
        raise InvalidGstRate(
            f"{rate.normalize()}% is not a GST rate in force on "
            f"{(on or date.today()).isoformat()}. Valid rates: {shown}."
        )
    if rate == Decimal("40"):
        warnings.append(
            "40% is a demerit rate. Compensation cess (if applicable to this "
            "item) is not included and must be added separately — needs CA review."
        )


def compute_line(
    *,
    description: str,
    quantity: Decimal,
    unit_price: Decimal,
    gst_rate: Decimal,
    is_interstate: bool,
    price_includes_gst: bool = False,
    hsn_sac: str | None = None,
    on: date | None = None,
) -> tuple[GstLineResult, list[str]]:
    warnings: list[str] = []
    rate = D(gst_rate) / Decimal("100")
    _check_rate(D(gst_rate), on, warnings)
    non_negative("quantity", D(quantity))
    non_negative("unit price", D(unit_price))

    gross = q2(D(quantity) * D(unit_price))
    if price_includes_gst:
        taxable = q2(gross / (Decimal("1") + rate))
        tax = gross - taxable
    else:
        taxable = gross
        tax = pct(taxable, rate)

    if is_interstate:
        cgst = sgst = ZERO
        igst = tax
    else:
        igst = ZERO
        cgst = q2(tax / Decimal("2"))
        sgst = tax - cgst  # keeps the split exact: cgst + sgst == tax

    result = GstLineResult(
        description=description,
        hsn_sac=hsn_sac,
        quantity=D(quantity),
        unit_price=q2(D(unit_price)),
        gst_rate=D(gst_rate),
        taxable_value=taxable,
        cgst=cgst,
        sgst=sgst,
        igst=igst,
        line_total=taxable + cgst + sgst + igst,
    )
    return result, warnings


def compute_invoice(
    lines: list[dict],
    *,
    is_interstate: bool,
    on: date | None = None,
    round_total: bool = True,
) -> GstResult:
    results: list[GstLineResult] = []
    warnings: list[str] = []
    for raw in lines:
        line, line_warnings = compute_line(
            description=raw.get("description", "Item"),
            quantity=D(raw.get("quantity", 1)),
            unit_price=D(raw.get("unit_price", 0)),
            gst_rate=D(raw.get("gst_rate", 0)),
            is_interstate=is_interstate,
            price_includes_gst=bool(raw.get("price_includes_gst", False)),
            hsn_sac=raw.get("hsn_sac"),
            on=on,
        )
        results.append(line)
        warnings.extend(w for w in line_warnings if w not in warnings)

    taxable = sum((l.taxable_value for l in results), ZERO)
    cgst = sum((l.cgst for l in results), ZERO)
    sgst = sum((l.sgst for l in results), ZERO)
    igst = sum((l.igst for l in results), ZERO)
    total_tax = cgst + sgst + igst
    gross = taxable + total_tax

    adjustment = ZERO
    rounded = gross
    if round_total:
        rounded = round_to_rupee(gross)
        adjustment = rounded - gross

    return GstResult(
        taxable_value=taxable,
        cgst=cgst,
        sgst=sgst,
        igst=igst,
        total_tax=total_tax,
        gross_total=gross,
        rounding_adjustment=adjustment,
        rounded_total=rounded,
        is_interstate=is_interstate,
        lines=results,
        rate_source=gst_source_for(on),
        warnings=warnings,
        needs_ca_review=bool(warnings),
    )


def single_transaction_gst(
    *, amount: Decimal, gst_rate: Decimal | None, is_interstate: bool,
    description: str = "", price_includes_gst: bool = False, on: date | None = None,
) -> dict:
    """The "GST on a transaction" helper used by the tax assistant.

    No rate -> advisory lookup, result flagged. Still no invented number: if
    the lookup finds nothing we say so instead of defaulting to 18%.
    """
    warnings: list[str] = []
    needs_review = False
    source: dict | None = None

    if gst_rate is None:
        suggestion = suggest_gst_rate(description)
        if suggestion is None:
            raise InvalidGstRate(
                "No GST rate supplied and no reliable mapping for this "
                "description. Enter the rate from the invoice, or ask your CA — "
                "the applicable rate depends on the exact HSN/SAC."
            )
        gst_rate = suggestion["rate"]
        needs_review = True
        source = {
            "kind": "advisory_hsn_map",
            "hsn_sac": suggestion["hsn_sac"],
            "label": suggestion["label"],
            "note": suggestion["note"],
        }
        warnings.append(
            "Rate suggested from an advisory HSN map — confirm against the "
            "CBIC schedule before issuing an invoice."
        )

    line, line_warnings = compute_line(
        description=description or "Transaction",
        quantity=Decimal("1"),
        unit_price=D(amount),
        gst_rate=D(gst_rate),
        is_interstate=is_interstate,
        price_includes_gst=price_includes_gst,
        on=on,
    )
    warnings.extend(line_warnings)
    gst_source = gst_source_for(on)

    return {
        "taxable_value": str(line.taxable_value),
        "gst_rate": str(line.gst_rate),
        "cgst": str(line.cgst),
        "sgst": str(line.sgst),
        "igst": str(line.igst),
        "total_tax": str(line.cgst + line.sgst + line.igst),
        "total": str(line.line_total),
        "taxable_value_inr": str(line.taxable_value),
        "supply_type": "inter-state (IGST)" if is_interstate else "intra-state (CGST + SGST)",
        "rate_source": source or {
            "kind": "supplied",
            "schedule": gst_source.get("schedule_id"),
            "url": gst_source.get("url"),
            "verified_on": gst_source.get("verified_on"),
        },
        "warnings": warnings,
        "needs_ca_review": needs_review or bool(warnings),
    }


def itc_summary(purchases: list[dict], sales: list[dict]) -> dict:
    """Input tax credit position for a period.

    purchases/sales rows: {"taxable_value", "gst_rate", "gst_amount"} as str|Decimal.
    Eligible ITC = GST paid on purchases (excluding blocked credits, which the
    caller marks with `blocked: true`).
    """
    itc_available = ZERO
    itc_blocked = ZERO
    output_tax = ZERO
    for row in purchases:
        amount = D(row.get("gst_amount", 0))
        if row.get("blocked"):
            itc_blocked += amount
        else:
            itc_available += amount
    for row in sales:
        output_tax += D(row.get("gst_amount", 0))

    net = output_tax - itc_available
    return {
        "output_tax": str(q2(output_tax)),
        "itc_available": str(q2(itc_available)),
        "itc_blocked": str(q2(itc_blocked)),
        "net_payable": str(q2(net)) if net >= 0 else "0.00",
        "carry_forward_credit": str(q2(-net)) if net < 0 else "0.00",
        "position": "payable" if net > 0 else ("refundable/carry-forward" if net < 0 else "nil"),
        "explanation": (
            "GST you collected on sales minus GST you paid on business "
            "purchases. If purchases carry more GST than sales, the excess "
            "carries forward (or is claimed as a refund in specific cases). "
            "Blocked credits under section 17(5) are excluded."
        ),
        "needs_ca_review": False,
    }


def gst_summary(transactions: list[dict], on: date | None = None) -> dict:
    """Period GST summary from stored transactions (amounts are net of GST)."""
    output = ZERO
    input_credit = ZERO
    per_rate: dict[str, dict] = {}
    for txn in transactions:
        rate = D(txn.get("gst_rate", 0))
        if rate == 0:
            continue
        bucket = per_rate.setdefault(
            str(rate.normalize()),
            {"rate": str(rate.normalize()), "taxable": ZERO, "tax": ZERO},
        )
        bucket["taxable"] += D(txn.get("amount", 0))
        bucket["tax"] += D(txn.get("gst_amount", 0))
        if txn.get("kind") == "income":
            output += D(txn.get("gst_amount", 0))
        else:
            input_credit += D(txn.get("gst_amount", 0))

    net = output - input_credit
    return {
        "output_tax": str(q2(output)),
        "input_tax_credit": str(q2(input_credit)),
        "net_payable": str(q2(net)) if net > 0 else "0.00",
        "carry_forward": str(q2(-net)) if net < 0 else "0.00",
        "by_rate": [
            {
                "rate": b["rate"],
                "taxable": str(q2(b["taxable"])),
                "tax": str(q2(b["tax"])),
            }
            for b in sorted(per_rate.values(), key=lambda b: Decimal(b["rate"]))
        ],
        "source": gst_source_for(on),
    }
