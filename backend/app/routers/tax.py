"""Tax routes — every number comes from app.engines, never from the model."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import settings
from app.deps import current_user
from app.engines.income_tax import advance_tax_schedule, compare_regimes, compute_income_tax
from app.engines.money import D, q2
from app.models import User
from app.rules import (
    RulesNotVerifiedError,
    UnknownFinancialYearError,
    available_financial_years,
    income_tax_rule_summary,
    suggest_gst_rate,
)
from app.rules import gst_source_for
from app.engines.gst import InvalidGstRate, single_transaction_gst, itc_summary
from app.schemas import GstCalcIn, TaxCompareIn, TaxEstimateIn

router = APIRouter(prefix="/api/tax", tags=["tax"])


def _fy(user: User, requested: str | None) -> str:
    return requested or user.financial_year


# --- rule provenance ---------------------------------------------------------
@router.get("/rules")
def rules_index() -> dict:
    years = []
    for fy in available_financial_years():
        years.append(income_tax_rule_summary(fy))
    return {
        "financial_years": years,
        "gst": gst_source_for(),
        "policy": (
            "Rates live in versioned YAML files with a source URL and a "
            "verification date. A rule file that is not marked verified is "
            "refused — the app shows 'needs CA review' instead of a number."
        ),
    }


@router.get("/rules/{financial_year}")
def rule_detail(financial_year: str) -> dict:
    try:
        return income_tax_rule_summary(financial_year)
    except UnknownFinancialYearError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# --- income tax ----------------------------------------------------------------
@router.post("/estimate")
def estimate(payload: TaxEstimateIn, user: User = Depends(current_user)) -> dict:
    try:
        result = compute_income_tax(
            financial_year=_fy(user, payload.financial_year),
            gross_income=payload.gross_income,
            regime=payload.regime,
            salaried=payload.salaried,
            age=payload.age,
            deductions=payload.deductions,
            special_rate_income=payload.special_rate_income,
        )
    except RulesNotVerifiedError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "error": "rules_not_verified",
                "financial_year": exc.financial_year,
                "message": (
                    f"Tax rules for {exc.financial_year} have not been verified "
                    "against an official source, so no estimate is produced. "
                    "This needs CA review."
                ),
                "detail": exc.detail,
            },
        ) from exc
    except (ValueError, UnknownFinancialYearError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    total = D(result["total_tax"])
    result["advance_tax"] = advance_tax_schedule(total) if total > Decimal("10000") else []
    result["advance_tax_note"] = (
        "Advance tax applies once liability exceeds ₹10,000 in a year (section 208)."
        if total > Decimal("10000")
        else "No advance tax instalments — liability is at or below ₹10,000."
    )
    return result


@router.post("/compare")
def compare(payload: TaxCompareIn, user: User = Depends(current_user)) -> dict:
    try:
        return compare_regimes(
            financial_year=_fy(user, payload.financial_year),
            gross_income=payload.gross_income,
            salaried=payload.salaried,
            age=payload.age,
            deductions=payload.deductions,
            special_rate_income=payload.special_rate_income,
        )
    except RulesNotVerifiedError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"error": "rules_not_verified", "financial_year": exc.financial_year,
             "message": f"{exc.financial_year} rules are not verified — needs CA review."},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


# --- GST -------------------------------------------------------------------------
@router.post("/gst/calculate")
def gst_calculate(payload: GstCalcIn) -> dict:
    try:
        return single_transaction_gst(
            amount=payload.amount,
            gst_rate=payload.gst_rate,
            is_interstate=payload.is_interstate,
            description=payload.description,
            price_includes_gst=payload.price_includes_gst,
        )
    except InvalidGstRate as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.get("/gst/suggest")
def gst_suggest(description: str = Query(min_length=2, max_length=200)) -> dict:
    suggestion = suggest_gst_rate(description)
    if suggestion is None:
        return {
            "found": False,
            "message": "No reliable mapping for that description — enter the rate from the invoice or ask your CA.",
            "needs_ca_review": True,
        }
    return {"found": True, "needs_ca_review": True, **{k: str(v) if isinstance(v, Decimal) else v
                                                      for k, v in suggestion.items()}}


@router.post("/gst/itc")
def gst_itc(payload: dict) -> dict:
    return itc_summary(payload.get("purchases", []), payload.get("sales", []))


@router.get("/deadlines")
def deadlines(financial_year: str | None = None) -> dict:
    """Statutory due dates. Marked verified only where the date is fixed by rule."""
    return {
        "items": [
            {"label": "GSTR-1 (monthly)", "due": "11th of the following month", "verified": True,
             "source": "https://www.gst.gov.in/help/returns"},
            {"label": "GSTR-3B (monthly)", "due": "20th of the following month", "verified": True,
             "source": "https://www.gst.gov.in/help/returns"},
            {"label": "GSTR-9 (annual)", "due": "31 December after the financial year", "verified": True,
             "source": "https://www.gst.gov.in/help/returns"},
            {"label": "TDS payment", "due": "7th of the following month", "verified": True,
             "source": "https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/tds" },
            {"label": "Advance tax instalments", "due": "15 Jun / 15 Sep / 15 Dec / 15 Mar", "verified": True,
             "source": "https://www.incometax.gov.in/"},
            {"label": "ITR filing (non-audit)", "due": "31 July after the financial year", "verified": False,
             "note": "Extended by notification in some years — confirm the current CBDT circular.", "source": None},
        ],
        "note": (
            "Due dates marked verified are fixed by statute or standing rule. "
            "Anything marked not verified must be confirmed against the current "
            "CBDT/CBIC circular before you rely on it."
        ),
    }
