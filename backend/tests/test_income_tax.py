"""Known-answer tests for the income tax engine.

Every expected value below was computed by hand from the slab table in
app/rules/in_income_tax/FY2025-26.yaml, independently of the engine code:

  New regime FY2025-26:  0-4L nil, 4-8L 5%, 8-12L 10%, 12-16L 15%,
                         16-20L 20%, 20-24L 25%, above 24L 30%.
                         Standard deduction 75,000. 87A: taxable <= 12L -> up to 60,000.
  Old regime:            0-2.5L nil, 2.5-5L 5%, 5-10L 20%, above 10L 30%.
                         Standard deduction 50,000. 87A: taxable <= 5L -> up to 12,500.
  Cess 4% on (tax + surcharge). Surcharge: 10% >50L, 15% >1cr, 25% >2cr (new caps at 25%).
"""
from decimal import Decimal

import pytest

from app.engines.income_tax import advance_tax_schedule, compare_regimes, compute_income_tax
from app.rules import RulesNotVerifiedError


def total(**kwargs) -> Decimal:
    kwargs.setdefault("financial_year", "FY2025-26")
    return Decimal(compute_income_tax(**kwargs)["total_tax"])


def test_new_regime_12l_salary_is_nil_by_rebate():
    # 12,00,000 - 75,000 standard = 11,25,000 taxable.
    # Slab tax = 4L*5% (20,000) + 3,25,000*10% (32,500) = 52,500.
    # 87A rebate caps at 60,000 and income <= 12L, so the whole 52,500 is rebated.
    result = compute_income_tax(financial_year="FY2025-26", gross_income=1200000, regime="new_regime")
    assert Decimal(result["slab_tax"]) == Decimal("52500.00")
    assert Decimal(result["rebate_87a"]) == Decimal("52500.00")
    assert Decimal(result["total_tax"]) == Decimal("0.00")
    assert result["needs_ca_review"] is False


def test_new_regime_20l_salary():
    # Taxable 19,25,000: 20,000 + 40,000 + 60,000 + 65,000 = 1,85,000
    # cess = 7,400 -> 1,92,400
    assert total(gross_income=2000000, regime="new_regime") == Decimal("192400.00")


def test_new_regime_rebate_boundary_at_12l_taxable():
    # Salary 12,80,000 -> taxable 12,05,000 -> slab 60,750.
    # Marginal relief: tax capped at income above 12L = 5,000; cess 200 -> 5,200.
    result = compute_income_tax(
        financial_year="FY2025-26", gross_income=1280000, regime="new_regime"
    )
    assert Decimal(result["tax_after_rebate"]) == Decimal("5000.00")
    assert Decimal(result["total_tax"]) == Decimal("5200.00")


def test_old_regime_with_80c_and_80d():
    # 10,00,000 - 50,000 std - 1,50,000 80C - 25,000 80D = 7,75,000
    # Slab: 2,50,000*5% = 12,500 + 2,75,000*20% = 55,000 -> 67,500; cess 2,700
    result = compute_income_tax(
        financial_year="FY2025-26",
        gross_income=1000000,
        regime="old_regime",
        deductions={"80C": 150000, "80D": 25000},
    )
    assert Decimal(result["taxable_income"]) == Decimal("775000.00")
    assert Decimal(result["slab_tax"]) == Decimal("67500.00")
    assert Decimal(result["total_tax"]) == Decimal("70200.00")


def test_old_regime_80c_is_capped_at_limit():
    # Claim 3,00,000 of 80C -> only 1,50,000 allowed.
    result = compute_income_tax(
        financial_year="FY2025-26",
        gross_income=1500000,
        regime="old_regime",
        deductions={"80C": 300000},
    )
    assert Decimal(result["deductions_applied"]) == Decimal("150000.00")
    assert result["deduction_detail"][0]["capped"] is True


def test_old_regime_rebate_below_5l():
    # 5,40,000 - 50,000 = 4,90,000 taxable; slab = 2,40,000*5% = 12,000;
    # 87A rebate 12,500 covers it entirely.
    result = compute_income_tax(
        financial_year="FY2025-26", gross_income=540000, regime="old_regime"
    )
    assert Decimal(result["taxable_income"]) == Decimal("490000.00")
    assert Decimal(result["slab_tax"]) == Decimal("12000.00")
    assert Decimal(result["rebate_87a"]) == Decimal("12000.00")
    assert Decimal(result["total_tax"]) == Decimal("0.00")


def test_new_regime_surcharge_60l():
    # Taxable 59,25,000 -> slab 13,57,500; surcharge 10% = 1,35,750;
    # no marginal relief (14,93,250 < ceiling 20,05,000);
    # cess 4% of 14,93,250 = 59,730 -> 15,52,980.
    result = compute_income_tax(
        financial_year="FY2025-26", gross_income=6000000, regime="new_regime"
    )
    assert Decimal(result["slab_tax"]) == Decimal("1357500.00")
    assert Decimal(result["surcharge"]) == Decimal("135750.00")
    assert Decimal(result["marginal_relief"]) == Decimal("0.00")
    assert Decimal(result["total_tax"]) == Decimal("1552980.00")


def test_new_regime_capital_gains_flagged():
    result = compute_income_tax(
        financial_year="FY2025-26",
        gross_income=2000000,
        regime="new_regime",
        special_rate_income=200000,
    )
    assert result["needs_ca_review"] is True
    assert any("Special-rate income" in w for w in result["warnings"])


def test_deductions_ignored_in_new_regime():
    result = compute_income_tax(
        financial_year="FY2025-26",
        gross_income=2000000,
        regime="new_regime",
        deductions={"80C": 150000},
    )
    assert Decimal(result["deductions_applied"]) == Decimal("0.00")
    assert "80C" in result["disallowed_deductions"]
    assert Decimal(result["total_tax"]) == Decimal("192400.00")


def test_fy2026_27_is_refused_not_guessed():
    with pytest.raises(RulesNotVerifiedError):
        compute_income_tax(financial_year="FY2026-27", gross_income=1000000)


def test_negative_income_rejected():
    from app.engines.money import MoneyError

    with pytest.raises(MoneyError):
        compute_income_tax(financial_year="FY2025-26", gross_income=-1)


def test_regime_comparison_picks_cheaper():
    # 15L salary, 80C 1.5L: old = taxable 13,00,000
    #   slabs 12,500 (2.5-5L @5%) + 1,00,000 (5-10L @20%) + 90,000 (3,00,000 @30%)
    #   = 2,02,500; cess 8,100 -> 2,10,600
    # new = taxable 14,25,000: 20,000+40,000+33,750 (2,25,000@15%) = 93,750; cess 3,750 = 97,500
    cmp = compare_regimes(
        financial_year="FY2025-26", gross_income=1500000, deductions={"80C": 150000}
    )
    assert Decimal(cmp["old_regime"]["total_tax"]) == Decimal("210600.00")
    assert Decimal(cmp["new_regime"]["total_tax"]) == Decimal("97500.00")
    assert cmp["recommended"] == "new_regime"
    assert Decimal(cmp["savings"]) == Decimal("113100.00")


def test_advance_tax_instalments_sum_to_total():
    rows = advance_tax_schedule("100000")
    assert [r["instalment_amount"] for r in rows] == [
        "15000.00", "30000.00", "30000.00", "25000.00"
    ]
    assert sum(Decimal(r["instalment_amount"]) for r in rows) == Decimal("100000.00")
