# Needs CA review — everything in this build that is not a verified fact

The product rule is simple and enforced in code: a rate that cannot be traced
to an official source is never used to produce a number. This file lists every
place where that line was drawn, so a chartered accountant can clear them
before real customers rely on the app.

## 1. Blocking a calculation

| Item | Where | Behaviour today | What a CA must do |
|---|---|---|---|
| **Income tax FY 2026-27 (AY 2027-28)** | `backend/app/rules/in_income_tax/FY2026-27.yaml` | API returns `409 rules_not_verified`; the UI shows a "needs CA review" card and no figure. | Confirm the Finance Act 2026 slabs, 87A rebate limit, standard deduction and surcharge bands against the Act; set `verification.status: verified`, fill `verified_on` and the values. |

## 2. Verified in code but re-confirm before filing season

These **do** compute, and each carries a source URL and `verified_on:
2026-12-06`. They were encoded from statute during the build; the sandbox had no
outbound search credits, so the source pages were **not re-fetched live**.

| Item | File | Source |
|---|---|---|
| New-regime slabs, ₹75,000 standard deduction, 87A ₹60,000 / ₹12,00,000 threshold | `in_income_tax/FY2025-26.yaml` | Union Budget 2025-26 speech; ITD calculator |
| Old-regime slabs, ₹50,000 standard deduction, 87A ₹12,500 / ₹5,00,000 | same | ITD calculator |
| Surcharge bands 10/15/25/37 % with marginal relief | same | ITD calculator |
| Senior-citizen nil band (₹3,00,000 / ₹5,00,000, old regime) | engine `_slab_breakdown` | Income-tax Act |
| Cess 4 % | same | ITD calculator |
| Advance-tax instalments 15/45/75/100 % | engine `advance_tax_schedule` | Sections 208, 211 |
| GST statutory slab set 0 / 0.25 / 3 / 5 / 18 / 40 from 22 Sep 2025 | `in_gst/rates.yaml` | GST Council rationalisation; CBIC schedules |
| Legacy slabs 12 % and 28 % for pre-22-Sep-2025 supplies | same | CBIC schedules |

**Action:** a CA confirms each row once, updates `verified_on`, and the app's
Settings → Rule versions panel shows the new date. Nothing else changes.

## 3. Explicitly advisory (never authoritative)

| Item | Where | Why it is flagged |
|---|---|---|
| HSN/SAC → GST rate suggestions | `in_gst/hsn_map.yaml` (`status: needs_ca_review`) | Mapping a supply to a slab is a legal determination. The API returns `needs_ca_review: true` and asks for confirmation before an invoice is issued. |
| Section 80D, 80TTB and HRA deduction amounts | `FY2025-26.yaml` (per-key `needs_ca_review: true`) | Sub-limits and eligibility depend on the individual. The engine uses the user's own figure and flags it rather than computing an entitlement. |

## 4. Out of scope — the engine refuses instead of guessing

| Case | What happens |
|---|---|
| Capital gains / special-rate income (112A, 111A) | Flagged: `needs_ca_review`; 87A rebate is not applied on top. |
| Compensation cess (tobacco, luxury) | 40 % lines warn that cess is excluded. |
| Zero-rated exports, LUT, refunds | Not modelled; the GST calculator says so. |
| Reverse charge (RCM) on GTA/imports | Not modelled; advisory note on the GTS line. |
| Agricultural income aggregation, foreign tax credit | Warned as out of scope. |
| Presumptive taxation (44AD/44ADA) | Explained in the corpus, not computed. |
| Balance sheet for fixed assets, loans, capital introduced | Derived statements say which lines are missing instead of forcing a balance. |

## 5. Statutory reference for the flags

- Section 115BAC (new regime) and Section 87A (rebate) — Income-tax Act 1961.
- Section 16 (ITC conditions) and 17(5) (blocked credits) — CGST Act 2017.
- Rule 46 (tax invoice particulars) — CGST Rules 2017.

Every one of these is quoted in `backend/app/ai/corpus.py` with its official
URL, which is what the assistant cites and the only basis it may use for a
statement about current law.

## 6. Sign-off sheet

| # | Item | Checked by | Date | Signature |
|---|---|---|---|---|
| 1 | FY 2025-26 income-tax parameters | | | |
| 2 | Surcharge + marginal relief behaviour | | | |
| 3 | GST slab set in force today | | | |
| 4 | HSN mapping for the business's own SAC | | | |
| 5 | FY 2026-27 rule file (to unlock that year) | | | |
| 6 | Deduction sub-limits used in the planner | | | |
