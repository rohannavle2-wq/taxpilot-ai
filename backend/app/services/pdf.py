"""PDF generation (ReportLab). Server-side, deterministic layout."""
from __future__ import annotations

from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.engines.money import D, inr, pct_label, q2, words_inr

NAVY = colors.HexColor("#0B2545")
GREEN = colors.HexColor("#1B998B")
LIGHT = colors.HexColor("#F4F6F9")
GREY = colors.HexColor("#6B7280")


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("Brand", parent=ss["Heading1"], fontSize=18, textColor=NAVY, spaceAfter=2))
    ss.add(ParagraphStyle("Muted", parent=ss["Normal"], fontSize=8.5, textColor=GREY, leading=11))
    ss.add(ParagraphStyle("Right", parent=ss["Normal"], fontSize=9, alignment=TA_RIGHT))
    ss.add(ParagraphStyle("CellR", parent=ss["Normal"], fontSize=8.5, alignment=TA_RIGHT))
    ss.add(ParagraphStyle("Cell", parent=ss["Normal"], fontSize=8.5))
    ss.add(ParagraphStyle("H2", parent=ss["Heading2"], fontSize=11, textColor=NAVY, spaceBefore=10, spaceAfter=4))
    return ss


def _money(value) -> str:
    return inr(D(value))


def invoice_pdf(invoice, user) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"Invoice {invoice.number}", author=user.business_name or user.full_name,
    )
    ss = _styles()
    story: list = []

    header = Table(
        [
            [
                Paragraph(f"<b>{user.business_name or user.full_name}</b>", ss["Brand"]),
                Paragraph(
                    f"<b>TAX INVOICE</b><br/>{invoice.number}<br/>"
                    f"{invoice.invoice_date.strftime('%d %b %Y')}",
                    ss["Right"],
                ),
            ]
        ],
        colWidths=[100 * mm, 68 * mm],
    )
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(header)
    story.append(Table([[""]], colWidths=[168 * mm], rowHeights=[2],
                       style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY)])))
    story.append(Spacer(1, 8))

    meta = [
        [
            Paragraph(
                f"<b>From</b><br/>{user.business_name or user.full_name}<br/>"
                f"GSTIN: {user.gstin or 'Not registered'}<br/>State code: {user.state_code}",
                ss["Muted"],
            ),
            Paragraph(
                f"<b>Bill to</b><br/>{invoice.client_name}<br/>"
                f"GSTIN: {invoice.client_gstin or 'Unregistered'}<br/>"
                f"Place of supply: {invoice.place_of_supply_state}",
                ss["Muted"],
            ),
            Paragraph(
                f"<b>Due</b><br/>{(invoice.due_date.strftime('%d %b %Y') if invoice.due_date else 'On receipt')}<br/>"
                f"<b>Status</b><br/>{invoice.status.title()}",
                ss["Muted"],
            ),
        ]
    ]
    meta_table = Table(meta, colWidths=[60 * mm, 60 * mm, 48 * mm])
    meta_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    head = ["#", "Description", "HSN/SAC", "Qty", "Rate", "Taxable", "GST", "Amount"]
    rows: list[list] = [head]
    for index, item in enumerate(invoice.items, start=1):
        rows.append(
            [
                str(index),
                Paragraph(item.description, ss["Cell"]),
                item.hsn_sac or "—",
                f"{D(item.quantity).normalize():f}",
                _money(item.unit_price),
                _money(item.taxable_value),
                f"{pct_label(D(item.gst_rate))}%",
                _money(item.line_total),
            ]
        )

    widths = [8 * mm, 52 * mm, 18 * mm, 12 * mm, 22 * mm, 24 * mm, 14 * mm, 26 * mm]
    items_table = Table(rows, colWidths=widths, repeatRows=1)
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDE3EA")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 1), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 8))

    totals = [["Taxable value", _money(invoice.subtotal)]]
    if D(invoice.cgst) > 0:
        totals.append(["CGST", _money(invoice.cgst)])
        totals.append(["SGST", _money(invoice.sgst)])
    if D(invoice.igst) > 0:
        totals.append(["IGST", _money(invoice.igst)])
    if D(invoice.rounding_adjustment) != 0:
        totals.append(["Rounding", _money(invoice.rounding_adjustment)])
    totals.append(["Total payable", _money(invoice.total)])

    totals_table = Table(totals, colWidths=[36 * mm, 32 * mm], hAlign="RIGHT")
    totals_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LINEABOVE", (0, -1), (-1, -1), 0.8, NAVY),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, -1), (-1, -1), NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(totals_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<b>Amount in words:</b> {words_inr(invoice.total)}", ss["Muted"]))

    if not invoice.is_gst:
        story.append(Spacer(1, 4))
        story.append(Paragraph("Non-GST invoice — GST not charged on this supply.", ss["Muted"]))
    if invoice.notes:
        story.append(Spacer(1, 8))
        story.append(Paragraph(f"<b>Notes</b><br/>{invoice.notes}", ss["Muted"]))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "Generated by TaxPilot AI. This is a computer-generated invoice; "
            "retain it for GST records. Verify GSTIN and rate before issuing.",
            ss["Muted"],
        )
    )

    doc.build(story)
    return buf.getvalue()


def report_pdf(title: str, subtitle: str, sections: list[dict]) -> bytes:
    """Generic report: {"heading", "rows": [[label, value], ...], "note"}."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm, title=title,
    )
    ss = _styles()
    story: list = [
        Paragraph(title, ss["Brand"]),
        Paragraph(subtitle, ss["Muted"]),
        Spacer(1, 10),
    ]
    for section in sections:
        story.append(Paragraph(section.get("heading", ""), ss["H2"]))
        rows = [[Paragraph(str(r[0]), ss["Cell"]), Paragraph(str(r[1]), ss["CellR"])] for r in section.get("rows", [])]
        if rows:
            table = Table(rows, colWidths=[110 * mm, 58 * mm])
            table.setStyle(
                TableStyle(
                    [
                        ("LINEBELOW", (0, 0), (-1, -2), 0.25, colors.HexColor("#E5E9EF")),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ]
                )
            )
            story.append(table)
        if section.get("note"):
            story.append(Spacer(1, 3))
            story.append(Paragraph(section["note"], ss["Muted"]))
        story.append(Spacer(1, 6))
    doc.build(story)
    return buf.getvalue()
