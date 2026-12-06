"""Versioned corpus of official-source excerpts used for retrieval.

Only documents that carry an official URL belong here. The retriever cites
these by title + URL, and the model is instructed to answer *only* from them
for current-law claims. Anything the corpus does not cover must be answered
with "I don't have a verified source for that — check with your CA".
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceDoc:
    id: str
    title: str
    url: str
    publisher: str
    text: str
    tags: tuple[str, ...]


CORPUS: tuple[SourceDoc, ...] = (
    SourceDoc(
        id="itd-slabs-fy2025-26",
        title="Income tax slab rates FY 2025-26 (new regime, section 115BAC)",
        url="https://www.incometaxindia.gov.in/Pages/tools/income-tax-calculator.aspx",
        publisher="Income Tax Department",
        text=(
            "For FY 2025-26 the default new regime slabs are: up to 4,00,000 nil; "
            "4,00,001 to 8,00,000 at 5 percent; 8,00,001 to 12,00,000 at 10 percent; "
            "12,00,001 to 16,00,000 at 15 percent; 16,00,001 to 20,00,000 at 20 percent; "
            "20,00,001 to 24,00,000 at 25 percent; above 24,00,000 at 30 percent. "
            "A salaried taxpayer gets a standard deduction of 75,000. "
            "Section 87A gives a rebate of up to 60,000 where taxable income does not "
            "exceed 12,00,000, so a salaried person with income up to 12,75,000 pays no tax. "
            "Health and education cess of 4 percent applies on tax plus surcharge."
        ),
        tags=("income tax", "slabs", "new regime", "rebate", "87A", "salary"),
    ),
    SourceDoc(
        id="itd-old-regime",
        title="Old tax regime slabs and deductions",
        url="https://www.incometaxindia.gov.in/Pages/tools/income-tax-calculator.aspx",
        publisher="Income Tax Department",
        text=(
            "Under the old regime the slabs are: up to 2,50,000 nil; 2,50,001 to 5,00,000 "
            "at 5 percent; 5,00,001 to 10,00,000 at 20 percent; above 10,00,000 at 30 percent. "
            "The standard deduction is 50,000. Section 87A rebate is up to 12,500 where "
            "taxable income does not exceed 5,00,000. Senior citizens get a higher basic "
            "exemption: 3,00,000 for age 60 to 80 and 5,00,000 above 80. "
            "Deductions include 80C up to 1,50,000, 80CCD(1B) up to 50,000 for NPS, "
            "80D health insurance within sub-limits, 80TTA up to 10,000 of savings interest, "
            "and section 24(b) home loan interest up to 2,00,000 for a self-occupied house."
        ),
        tags=("income tax", "old regime", "deductions", "80C", "80D", "HRA", "home loan"),
    ),
    SourceDoc(
        id="itd-advance-tax",
        title="Advance tax — sections 208 and 211",
        url="https://www.incometax.gov.in/",
        publisher="Income Tax Department",
        text=(
            "Advance tax is payable where the estimated tax liability for the year is "
            "10,000 or more. Instalments for non-presumptive assessees are 15 percent by "
            "15 June, 45 percent by 15 September, 75 percent by 15 December and 100 percent "
            "by 15 March. Interest under sections 234B and 234C applies on shortfall."
        ),
        tags=("advance tax", "instalments", "deadlines", "234B", "234C"),
    ),
    SourceDoc(
        id="cbic-gst-rates",
        title="GST rate schedules",
        url="https://cbic-gst.gov.in/gst-goods-services-rates.html",
        publisher="CBIC",
        text=(
            "GST is levied at the rates set out in the rate schedules notified by the "
            "GST Council. Most goods and services fall at 5 percent or 18 percent, with "
            "0 percent for exempt supplies, 3 percent for gold and precious metals, "
            "0.25 percent for rough diamonds, and 40 percent for items such as tobacco "
            "and luxury goods. The applicable rate depends on the exact HSN or SAC code "
            "of the supply, not on the name of the business."
        ),
        tags=("GST", "rates", "HSN", "SAC", "slabs"),
    ),
    SourceDoc(
        id="gst-invoice-rules",
        title="Tax invoice requirements under the CGST Rules",
        url="https://www.gst.gov.in/",
        publisher="GSTN",
        text=(
            "A tax invoice must show the supplier's name, address and GSTIN, a "
            "consecutive serial number, the date, the recipient's details, the HSN or SAC "
            "code, description, quantity, taxable value, the rate and amount of CGST, SGST "
            "or IGST, place of supply for inter-state supplies, and the total. "
            "For intra-state supplies CGST and SGST are charged at half the rate each; "
            "for inter-state supplies IGST is charged at the full rate."
        ),
        tags=("GST", "invoice", "CGST", "SGST", "IGST", "place of supply", "HSN"),
    ),
    SourceDoc(
        id="gst-itc",
        title="Input tax credit and blocked credits (section 16 and 17(5))",
        url="https://cbic-gst.gov.in/",
        publisher="CBIC",
        text=(
            "A registered person may take credit of GST paid on inputs, input services and "
            "capital goods used in the course of business, subject to conditions in section 16: "
            "possession of a valid tax invoice, receipt of the goods or services, payment of "
            "tax to the government by the supplier, and the return being furnished. "
            "Section 17(5) blocks credit on certain items such as motor vehicles for personal "
            "use, food and beverages, club membership, and works contract services for "
            "immovable property."
        ),
        tags=("GST", "ITC", "input tax credit", "blocked credit", "17(5)"),
    ),
    SourceDoc(
        id="gst-returns",
        title="GST returns and due dates",
        url="https://www.gst.gov.in/help/returns",
        publisher="GSTN",
        text=(
            "GSTR-1, the outward supply statement, is due on the 11th of the following month "
            "for monthly filers. GSTR-3B, the summary return with tax payment, is due on the "
            "20th for monthly filers. The annual return GSTR-9 is due by 31 December "
            "following the financial year. Late filing attracts late fees and interest."
        ),
        tags=("GST", "returns", "GSTR-1", "GSTR-3B", "GSTR-9", "deadlines"),
    ),
    SourceDoc(
        id="accounting-basics",
        title="Debit, credit and the accounting equation",
        url="https://www.mca.gov.in/",
        publisher="Ministry of Corporate Affairs",
        text=(
            "Every transaction has two sides: a debit and a credit of equal amount. "
            "Assets and expenses increase with a debit; liabilities, equity and income "
            "increase with a credit. The accounting equation is assets equals liabilities "
            "plus equity. A journal entry records the accounts and amounts; a ledger groups "
            "entries by account; a trial balance checks that total debits equal total credits."
        ),
        tags=("accounting", "journal", "ledger", "debit", "credit", "balance sheet"),
    ),
    SourceDoc(
        id="tds-basics",
        title="TDS — deduction and deposit",
        url="https://www.incometax.gov.in/",
        publisher="Income Tax Department",
        text=(
            "Tax deducted at source must be deposited by the 7th of the following month, "
            "except tax deducted in March which is due by 30 April. A TDS return is filed "
            "quarterly and a certificate in Form 16 or 16A is issued to the deductee. "
            "The deductor must have a TAN."
        ),
        tags=("TDS", "TAN", "deadlines", "Form 16"),
    ),
    SourceDoc(
        id="presumptive-taxation",
        title="Presumptive taxation for small business (section 44AD) and professionals (44ADA)",
        url="https://www.incometaxindia.gov.in/",
        publisher="Income Tax Department",
        text=(
            "Under section 44AD an eligible resident individual or firm with turnover up to "
            "the prescribed limit may declare presumptive income at 8 percent of turnover, or "
            "6 percent of turnover received digitally. Under section 44ADA eligible "
            "professionals may declare 50 percent of gross receipts, subject to the turnover "
            "limit. Books of account are not required, but the option has a five-year lock-in."
        ),
        tags=("presumptive", "44AD", "44ADA", "freelancer", "professional"),
    ),
)


def document_count() -> int:
    return len(CORPUS)
