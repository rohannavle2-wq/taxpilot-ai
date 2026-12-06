"""Versioned rule sets, loaded from YAML data files.

Design contract (see spec "Calculation rules"): a rule file is usable only
when its `verification.status` is `verified`. Anything else raises
`RulesNotVerifiedError`, which the API turns into a 409 with a
"needs CA review" payload — never a silently guessed number.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).resolve().parent
INCOME_TAX_DIR = RULES_DIR / "in_income_tax"
GST_DIR = RULES_DIR / "in_gst"


class RulesError(Exception):
    """Base for rule-layer problems."""


class RulesNotVerifiedError(RulesError):
    def __init__(self, financial_year: str, detail: str):
        self.financial_year = financial_year
        self.detail = detail
        super().__init__(f"{financial_year} rules are not verified: {detail}")


class UnknownFinancialYearError(RulesError):
    def __init__(self, financial_year: str, available: list[str]):
        self.available = available
        super().__init__(f"No rules for {financial_year}. Available: {', '.join(available)}")


def _read(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache(maxsize=None)
def _income_tax_raw(financial_year: str) -> dict:
    path = INCOME_TAX_DIR / f"{financial_year}.yaml"
    if not path.exists():
        raise UnknownFinancialYearError(financial_year, available_financial_years())
    return _read(path)


def available_financial_years() -> list[str]:
    return sorted(p.stem for p in INCOME_TAX_DIR.glob("FY*.yaml"))


def income_tax_rule_set(financial_year: str) -> dict:
    data = _income_tax_raw(financial_year)
    status = (data.get("verification") or {}).get("status")
    if status != "verified":
        raise RulesNotVerifiedError(
            financial_year,
            (data.get("verification") or {}).get("blocking_reason")
            or "rule file carries no verified status",
        )
    return data


def income_tax_rule_summary(financial_year: str) -> dict:
    """Safe metadata for the UI, even when the file is not usable."""
    data = _income_tax_raw(financial_year)
    verification = data.get("verification") or {}
    return {
        "financial_year": data.get("financial_year", financial_year),
        "assessment_year": data.get("assessment_year"),
        "verified": verification.get("status") == "verified",
        "verification_status": verification.get("status"),
        "verified_on": verification.get("verified_on"),
        "blocking_reason": verification.get("blocking_reason"),
        "sources": [
            {"id": key, **value} for key, value in (data.get("sources") or {}).items()
        ],
        "regimes": [
            name for name in ("new_regime", "old_regime") if isinstance(data.get(name), dict)
        ],
    }


@lru_cache(maxsize=1)
def gst_rules() -> dict:
    return _read(GST_DIR / "rates.yaml")


@lru_cache(maxsize=1)
def hsn_map() -> dict:
    return _read(GST_DIR / "hsn_map.yaml")


def gst_schedule_for(d: date | None = None) -> dict:
    """Return the rate schedule in force on a date (default today)."""
    when = (d or date.today()).isoformat()
    for schedule in gst_rules().get("schedules", []):
        start = schedule.get("effective_from")
        end = schedule.get("effective_to")
        if start and when >= start and (end is None or when <= end):
            return schedule
    # Fall back to the newest schedule rather than guessing a rate set.
    schedules = sorted(
        gst_rules().get("schedules", []), key=lambda s: s.get("effective_from", "")
    )
    if not schedules:
        raise RulesError("No GST schedules configured")
    return schedules[-1]


def gst_allowed_rates(d: date | None = None) -> list[Decimal]:
    return [Decimal(str(s)) for s in gst_schedule_for(d).get("slabs", [])]


def gst_source_for(d: date | None = None) -> dict:
    schedule = gst_schedule_for(d)
    source = (gst_rules().get("sources") or {}).get(schedule.get("source"), {})
    return {
        "schedule_id": schedule.get("id"),
        "schedule_label": schedule.get("label"),
        "effective_from": schedule.get("effective_from"),
        "title": source.get("title"),
        "url": source.get("url"),
        "publisher": source.get("publisher"),
        "verified_on": gst_rules().get("verified_on"),
    }


def suggest_gst_rate(text: str) -> dict | None:
    """Advisory HSN -> rate suggestion. Always reports needs_ca_review."""
    if not text:
        return None
    haystack = text.lower()
    best = None
    best_len = 0
    for entry in hsn_map().get("common_categories", []):
        for needle in (entry.get("key", ""), entry.get("label", "")):
            for token in str(needle).lower().replace("/", " ").split():
                if len(token) > 3 and token in haystack and len(token) > best_len:
                    best, best_len = entry, len(token)
    if not best:
        return None
    return {
        "hsn_sac": best.get("hsn_sac"),
        "rate": Decimal(str(best.get("rate"))),
        "label": best.get("label"),
        "confidence": "suggestion",
        "needs_ca_review": True,
        "note": best.get("note"),
        "source": (hsn_map().get("rationale") or "HSN mapping is advisory"),
    }
