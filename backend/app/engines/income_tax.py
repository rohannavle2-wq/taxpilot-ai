"""Income tax engine — deterministic, slab-by-slab, fully auditable.

The returned `steps` list is the *only* thing the AI is allowed to narrate:
the model explains these numbers, it never produces them.

Rules come from app/rules/in_income_tax/<FY>.yaml and are refused when the
file is not verified.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from app.engines.money import D, ZERO, MoneyError, non_negative, pct_label, q2, round_to_rupee
from app.rules import income_tax_rule_set

CESS_NAME = "Health and Education Cess"


class TaxInputError(MoneyError):
    pass


@dataclass
class RegimeResult:
    regime: str
    regime_label: str
    gross_income: Decimal
    standard_deduction: Decimal
    deductions_applied: Decimal
    deduction_detail: list[dict]
    taxable_income: Decimal
    slab_tax: Decimal
    rebate_87a: Decimal
    tax_after_rebate: Decimal
    surcharge: Decimal
    marginal_relief: Decimal
    cess: Decimal
    total_tax: Decimal
    effective_rate: Decimal
    steps: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    needs_ca_review: bool = False
    disallowed_deductions: list[str] = field(default_factory=list)


def _slab_breakdown(taxable: Decimal, slabs: list[dict], age_shift: Decimal = ZERO) -> tuple[Decimal, list[dict]]:
    """Walk the slab table. `age_shift` widens the nil band for senior citizens."""
    total = ZERO
    rows: list[dict] = []
    lower = ZERO

    for index, slab in enumerate(slabs):
        upper_raw = slab.get("upto")
        upper = Decimal(str(upper_raw)) if upper_raw is not None else None
        rate = Decimal(str(slab.get("rate", 0)))

        # Senior-citizen concession only touches the first (nil) slab.
        band_lower = lower
        band_upper = upper
        if index == 0 and age_shift > 0 and upper is not None:
            band_upper = upper + age_shift

        if band_upper is None:
            amount_in_band = max(ZERO, taxable - band_lower)
        else:
            amount_in_band = max(ZERO, min(taxable, band_upper) - band_lower)

        tax = q2(amount_in_band * rate)
        rows.append(
            {
                "from": str(band_lower),
                "to": str(band_upper) if band_upper is not None else None,
                "rate_percent": pct_label(rate * 100),
                "income_in_band": str(q2(amount_in_band)),
                "tax": str(tax),
            }
        )
        total += tax
        if band_upper is None or taxable <= band_upper:
            break
        lower = band_upper

    return q2(total), rows


def _surcharge(
    tax_before_surcharge: Decimal,
    taxable: Decimal,
    bands: list[dict],
    slab_lookup,
) -> tuple[Decimal, Decimal, str | None]:
    """Surcharge with statutory marginal relief at each band boundary."""
    applicable = [b for b in bands if taxable > Decimal(str(b["above"]))]
    if not applicable:
        return ZERO, ZERO, None

    band = max(applicable, key=lambda b: Decimal(str(b["above"])))
    rate = Decimal(str(band["rate"]))
    threshold = Decimal(str(band["above"]))
    previous = [b for b in bands if Decimal(str(b["above"])) < threshold]
    prev_rate = Decimal(str(previous[-1]["rate"])) if previous else ZERO

    surcharge = q2(tax_before_surcharge * rate)

    # Marginal relief: tax + surcharge may not exceed the tax on the band
    # threshold plus the income above the threshold.
    tax_at_threshold = slab_lookup(threshold)
    ceiling = tax_at_threshold * (Decimal("1") + prev_rate) + (taxable - threshold)
    relief = ZERO
    if tax_before_surcharge + surcharge > ceiling:
        relief = tax_before_surcharge + surcharge - ceiling
        surcharge = max(ZERO, surcharge - relief)

    label = f"{rate * 100:.0f}% surcharge above ₹{threshold:,.0f}"
    return q2(surcharge), q2(relief), label


def _compute_regime(
    *,
    regime: str,
    rules: dict,
    gross: Decimal,
    salaried: bool,
    age: int,
    deductions: dict[str, Decimal],
    special_rate_income: Decimal,
) -> RegimeResult:
    config = rules[regime]
    warnings: list[str] = []
    needs_review = False

    standard = ZERO
    if salaried:
        standard = Decimal(str(config.get("standard_deduction") or 0))

    # --- old-regime deductions, capped at their statutory limits -----------
    deduction_detail: list[dict] = []
    applied = ZERO
    disallowed: list[str] = []
    if regime == "old_regime":
        table = config.get("deductions") or {}
        for code, amount in deductions.items():
            spec = table.get(code)
            if not spec:
                disallowed.append(code)
                continue
            limit = spec.get("limit")
            capped = D(amount)
            if limit is not None:
                capped = min(capped, Decimal(str(limit)))
            applied += capped
            deduction_detail.append(
                {
                    "code": code,
                    "label": spec.get("label"),
                    "claimed": str(q2(D(amount))),
                    "allowed": str(q2(capped)),
                    "limit": str(limit) if limit is not None else None,
                    "capped": limit is not None and D(amount) > Decimal(str(limit)),
                    "needs_ca_review": bool(spec.get("needs_ca_review")),
                }
            )
            if spec.get("needs_ca_review") and D(amount) > 0:
                needs_review = True
                warnings.append(
                    f"Section {code} has sub-limits or eligibility conditions — "
                    "amount used is your figure, not a computed entitlement."
                )
    else:
        disallowed = list(config.get("disallowed_deductions") or [])
        if deductions:
            warnings.append(
                "You entered deductions that the new regime does not allow "
                f"({', '.join(sorted(deductions))}). They do not reduce tax here."
            )

    # Senior citizens get a wider nil band under the old regime only.
    age_shift = ZERO
    if regime == "old_regime" and age >= 80:
        age_shift = Decimal("250000")
    elif regime == "old_regime" and age >= 60:
        age_shift = Decimal("50000")

    deductions_total = standard + applied
    taxable_normal = max(ZERO, gross - special_rate_income - deductions_total)
    taxable = taxable_normal + special_rate_income

    slab_tax, slab_rows = _slab_breakdown(taxable_normal, config["slabs"], age_shift)

    # --- section 87A -------------------------------------------------------
    rebate = ZERO
    config_87a = config.get("rebate_87a") or {}
    threshold = Decimal(str(config_87a.get("threshold", 0)))
    max_rebate = Decimal(str(config_87a.get("max_rebate", 0)))
    if special_rate_income > 0:
        needs_review = True
        warnings.append(
            "Special-rate income (capital gains etc.) is present. Section 87A "
            "rebate and slab treatment for that income are not computed here — "
            "needs CA review."
        )
    elif taxable <= threshold and threshold > 0:
        rebate = min(slab_tax, max_rebate)
    elif config_87a.get("marginal_relief") and threshold > 0 and taxable > threshold:
        # Notional rebate capped: tax cannot exceed income above the threshold.
        excess = taxable - threshold
        if slab_tax > excess:
            rebate = slab_tax - excess

    tax_after_rebate = max(ZERO, slab_tax - rebate)

    def _slab_at(income: Decimal) -> Decimal:
        value, _ = _slab_breakdown(income, config["slabs"], age_shift)
        return value

    surcharge, relief, surcharge_label = _surcharge(
        tax_after_rebate, taxable, config.get("surcharge") or [], _slab_at
    )
    if surcharge > 0:
        warnings.append(f"Highest surcharge band applies: {surcharge_label}.")

    cess = q2((tax_after_rebate + surcharge) * Decimal(str(rules["cess"]["rate"])))
    total = q2(tax_after_rebate + surcharge + cess)
    effective = q2(total / gross * 100) if gross > 0 else ZERO

    steps: list[dict] = [
        {
            "label": "Gross annual income",
            "amount": str(q2(gross)),
            "detail": "Total income before any deduction",
        }
    ]
    if special_rate_income > 0:
        steps.append(
            {
                "label": "Special-rate income (set aside)",
                "amount": str(q2(special_rate_income)),
                "detail": "Taxed under its own provisions — not slab-taxed here",
            }
        )
    if salaried:
        steps.append(
            {
                "label": "Standard deduction",
                "amount": str(q2(standard)),
                "detail": "Flat deduction for salary/pension income",
            }
        )
    if regime == "old_regime" and deduction_detail:
        for item in deduction_detail:
            steps.append(
                {
                    "label": f"Section {item['code']} deduction",
                    "amount": str(item["allowed"]),
                    "detail": item["label"]
                    + (f" (capped from {item['claimed']})" if item["capped"] else ""),
                    "needs_ca_review": item["needs_ca_review"],
                }
            )
    steps.append(
        {
            "label": "Taxable income",
            "amount": str(q2(taxable_normal)),
            "detail": "Income on which slab rates apply",
        }
    )
    steps.append(
        {
            "label": "Tax before rebate",
            "amount": str(slab_tax),
            "detail": "Slab-by-slab; see slab_breakdown",
            "slabs": slab_rows,
        }
    )
    steps.append(
        {
            "label": "Section 87A rebate",
            "amount": str(q2(rebate)),
            "detail": (
                f"Available where taxable income is at or below "
                f"₹{threshold:,.0f}; capped at ₹{max_rebate:,.0f}"
                if threshold
                else "Not applicable"
            ),
        }
    )
    steps.append(
        {
            "label": "Surcharge",
            "amount": str(surcharge),
            "detail": surcharge_label or "Not applicable at this income level",
        }
    )
    if relief > 0:
        steps.append(
            {
                "label": "Marginal relief",
                "amount": str(relief),
                "detail": "Caps the jump at the surcharge threshold",
            }
        )
    steps.append(
        {"label": CESS_NAME + " @ 4%", "amount": str(cess), "detail": "On tax plus surcharge"}
    )
    steps.append({"label": "Total tax payable", "amount": str(total), "detail": "Rounded to the rupee"})

    if age >= 60 and regime == "new_regime":
        warnings.append(
            "New regime has no extra senior-citizen exemption; only the old "
            "regime widens the nil band."
        )
    if gross > Decimal("5000000"):
        warnings.append("High-income case: surcharge and marginal relief are applied; get a CA to confirm.")

    return RegimeResult(
        regime=regime,
        regime_label=config.get("name", regime),
        gross_income=q2(gross),
        standard_deduction=q2(standard),
        deductions_applied=q2(applied),
        deduction_detail=deduction_detail,
        taxable_income=q2(taxable),
        slab_tax=slab_tax,
        rebate_87a=q2(rebate),
        tax_after_rebate=q2(tax_after_rebate),
        surcharge=surcharge,
        marginal_relief=relief,
        cess=cess,
        total_tax=total,
        effective_rate=effective,
        steps=steps,
        warnings=warnings,
        needs_ca_review=needs_review,
        disallowed_deductions=disallowed,
    )


def _to_dict(r: RegimeResult) -> dict:
    return {
        "regime": r.regime,
        "regime_label": r.regime_label,
        "gross_income": str(r.gross_income),
        "standard_deduction": str(r.standard_deduction),
        "deductions_applied": str(r.deductions_applied),
        "deduction_detail": r.deduction_detail,
        "taxable_income": str(r.taxable_income),
        "slab_tax": str(r.slab_tax),
        "rebate_87a": str(r.rebate_87a),
        "tax_after_rebate": str(r.tax_after_rebate),
        "surcharge": str(r.surcharge),
        "marginal_relief": str(r.marginal_relief),
        "cess": str(r.cess),
        "total_tax": str(r.total_tax),
        "total_tax_rounded": str(round_to_rupee(r.total_tax)),
        "effective_rate_percent": str(r.effective_rate),
        "steps": r.steps,
        "warnings": r.warnings,
        "needs_ca_review": r.needs_ca_review,
        "disallowed_deductions": r.disallowed_deductions,
    }


def compute_income_tax(
    *,
    financial_year: str,
    gross_income: Decimal | str | int,
    regime: str = "new_regime",
    salaried: bool = True,
    age: int = 30,
    deductions: dict[str, Decimal | str | int] | None = None,
    special_rate_income: Decimal | str | int = 0,
) -> dict:
    if regime not in ("new_regime", "old_regime"):
        raise TaxInputError("regime must be 'new_regime' or 'old_regime'")
    gross = non_negative("gross income", D(gross_income))
    special = non_negative("special-rate income", D(special_rate_income))
    if special > gross:
        raise TaxInputError("Special-rate income cannot exceed gross income")
    rules = income_tax_rule_set(financial_year)
    parsed = {k: non_negative(f"deduction {k}", D(v)) for k, v in (deductions or {}).items()}

    result = _compute_regime(
        regime=regime,
        rules=rules,
        gross=gross,
        salaried=salaried,
        age=age,
        deductions=parsed,
        special_rate_income=special,
    )
    payload = _to_dict(result)
    payload["financial_year"] = rules["financial_year"]
    payload["assessment_year"] = rules.get("assessment_year")
    payload["rule_source"] = (rules.get("sources") or {}).get(
        "budget_2025" if regime == "new_regime" else "itd_calculator", {}
    )
    payload["verified_on"] = (rules.get("verification") or {}).get("verified_on")
    return payload


def compare_regimes(
    *,
    financial_year: str,
    gross_income: Decimal | str | int,
    salaried: bool = True,
    age: int = 30,
    deductions: dict[str, Decimal | str | int] | None = None,
    special_rate_income: Decimal | str | int = 0,
) -> dict:
    old = compute_income_tax(
        financial_year=financial_year,
        gross_income=gross_income,
        regime="old_regime",
        salaried=salaried,
        age=age,
        deductions=deductions,
        special_rate_income=special_rate_income,
    )
    new = compute_income_tax(
        financial_year=financial_year,
        gross_income=gross_income,
        regime="new_regime",
        salaried=salaried,
        age=age,
        deductions={},  # not allowed under 115BAC
        special_rate_income=special_rate_income,
    )
    old_total = Decimal(old["total_tax"])
    new_total = Decimal(new["total_tax"])
    better = "new_regime" if new_total <= old_total else "old_regime"
    savings = abs(old_total - new_total)
    return {
        "financial_year": financial_year,
        "old_regime": old,
        "new_regime": new,
        "recommended": better,
        "savings": str(q2(savings)),
        "explanation": (
            f"The {('new' if better == 'new_regime' else 'old')} regime is lower "
            f"by ₹{savings:,.2f} on these inputs. This is arithmetic on the "
            "figures you supplied, not tax advice — eligibility conditions "
            "(HRA, home loan, 80C caps) can change the answer."
        ),
        "needs_ca_review": old["needs_ca_review"] or new["needs_ca_review"],
    }


def advance_tax_schedule(total_tax: Decimal | str) -> list[dict]:
    """Section 208/211 instalment schedule for a non-presumptive assessee."""
    total = D(total_tax)
    instalments = [
        ("15 June", Decimal("0.15")),
        ("15 September", Decimal("0.45")),
        ("15 December", Decimal("0.75")),
        ("15 March", Decimal("1.00")),
    ]
    prior = ZERO
    rows = []
    for label, cumulative in instalments:
        due = q2(total * cumulative)
        rows.append(
            {
                "due_date": label,
                "cumulative_percent": str(cumulative * 100),
                "cumulative_amount": str(due),
                "instalment_amount": str(q2(due - prior)),
            }
        )
        prior = due
    return rows
