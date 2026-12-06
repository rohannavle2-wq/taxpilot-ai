"""Known-answer tests for the GST engine."""
from datetime import date
from decimal import Decimal

import pytest

from app.engines.gst import InvalidGstRate, compute_invoice, compute_line, itc_summary, single_transaction_gst

TODAY = date(2026, 12, 6)


def test_intra_state_split_is_exact():
    # 2 x 1,000 @ 18% = taxable 2,000, tax 360, CGST 180, SGST 180.
    line, _ = compute_line(
        description="Consulting", quantity=Decimal("2"), unit_price=Decimal("1000"),
        gst_rate=Decimal("18"), is_interstate=False, on=TODAY,
    )
    assert line.taxable_value == Decimal("2000.00")
    assert line.cgst == Decimal("180.00")
    assert line.sgst == Decimal("180.00")
    assert line.igst == Decimal("0.00")
    assert line.line_total == Decimal("2360.00")


def test_inter_state_goes_to_igst():
    line, _ = compute_line(
        description="Consulting", quantity=Decimal("1"), unit_price=Decimal("1000"),
        gst_rate=Decimal("18"), is_interstate=True, on=TODAY,
    )
    assert line.igst == Decimal("180.00")
    assert line.cgst == Decimal("0.00") and line.sgst == Decimal("0.00")


def test_odd_rate_split_keeps_total_exact():
    # 999 @ 5% = 49.95 tax; CGST 24.98 (round half up) and SGST absorbs the rest.
    line, _ = compute_line(
        description="Transport", quantity=Decimal("1"), unit_price=Decimal("999"),
        gst_rate=Decimal("5"), is_interstate=False, on=TODAY,
    )
    assert line.cgst + line.sgst == Decimal("49.95")


def test_price_inclusive_back_calculates():
    # 1,180 inclusive of 18% -> taxable 1,000, tax 180.
    line, _ = compute_line(
        description="Inclusive", quantity=Decimal("1"), unit_price=Decimal("1180"),
        gst_rate=Decimal("18"), is_interstate=False, price_includes_gst=True, on=TODAY,
    )
    assert line.taxable_value == Decimal("1000.00")
    assert line.cgst == Decimal("90.00") and line.sgst == Decimal("90.00")


def test_invoice_totals_and_rounding():
    result = compute_invoice(
        [
            {"description": "Design", "quantity": 1, "unit_price": 45000, "gst_rate": 18},
            {"description": "Hosting", "quantity": 1, "unit_price": 1234.56, "gst_rate": 18},
        ],
        is_interstate=False,
        on=TODAY,
    )
    assert result.taxable_value == Decimal("46234.56")
    assert result.cgst == Decimal("4161.11")   # 8,322.22 / 2
    assert result.sgst == Decimal("4161.11")
    assert result.gross_total == Decimal("54556.78")
    assert result.rounded_total == Decimal("54557")
    assert result.rounding_adjustment == Decimal("0.22")


def test_rate_not_in_force_is_rejected():
    # 12% was rationalised away for supplies on/after 22 Sep 2025.
    with pytest.raises(InvalidGstRate):
        compute_line(
            description="Old rate", quantity=1, unit_price=100, gst_rate=12,
            is_interstate=False, on=TODAY,
        )


def test_legacy_rate_allowed_for_historic_invoice():
    line, _ = compute_line(
        description="Old rate", quantity=1, unit_price=100, gst_rate=12,
        is_interstate=False, on=date(2024, 6, 1),
    )
    assert line.line_total == Decimal("112.00")


def test_zero_rated_line():
    line, _ = compute_line(
        description="Exempt", quantity=1, unit_price=500, gst_rate=0,
        is_interstate=False, on=TODAY,
    )
    assert line.line_total == Decimal("500.00")


def test_single_transaction_with_rate():
    out = single_transaction_gst(
        amount=Decimal("10000"), gst_rate=Decimal("18"), is_interstate=False,
        description="Consulting", on=TODAY,
    )
    assert out["cgst"] == "900.00" and out["sgst"] == "900.00"
    assert out["total"] == "11800.00"
    assert out["needs_ca_review"] is False


def test_single_transaction_without_rate_uses_advisory_map_and_flags():
    out = single_transaction_gst(
        amount=Decimal("1000"), gst_rate=None, is_interstate=False,
        description="professional consulting services", on=TODAY,
    )
    assert out["gst_rate"] == "18"
    assert out["needs_ca_review"] is True
    assert out["rate_source"]["kind"] == "advisory_hsn_map"


def test_single_transaction_unknown_description_refuses():
    with pytest.raises(InvalidGstRate):
        single_transaction_gst(
            amount=Decimal("1000"), gst_rate=None, is_interstate=True,
            description="miscellaneous thing", on=TODAY,
        )


def test_itc_netting():
    out = itc_summary(
        purchases=[{"gst_amount": "1800"}, {"gst_amount": "200", "blocked": True}],
        sales=[{"gst_amount": "5400"}],
    )
    assert out["itc_available"] == "1800.00"
    assert out["itc_blocked"] == "200.00"
    assert out["net_payable"] == "3600.00"
    assert out["position"] == "payable"


def test_itc_carry_forward_when_credits_exceed_output():
    out = itc_summary(purchases=[{"gst_amount": "5000"}], sales=[{"gst_amount": "1000"}])
    assert out["net_payable"] == "0.00"
    assert out["carry_forward_credit"] == "4000.00"
