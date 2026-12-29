"""CSV export with spreadsheet formula escaping."""

from __future__ import annotations

import csv
import io
from decimal import ROUND_HALF_UP, Decimal

from .schemas import ComparisonResult, DocumentData, LineItem, MatchRow

HEADERS = [
    "status",
    "item",
    "po_quantity",
    "invoice_quantity",
    "po_unit_price",
    "invoice_unit_price",
    "original_amount",
    "invoiced_amount",
    "difference",
    "reason",
]

FORMULA_STARTERS = ("=", "+", "-", "@")
STATUS_LABELS = {
    "matched": "Matched",
    "fuzzy_pending": "Fuzzy match - needs decision",
    "fuzzy_confirmed": "Fuzzy match confirmed",
    "missing_in_invoice": "Missing on invoice",
    "extra_in_invoice": "Extra on invoice",
}


def escape_csv_cell(value: object) -> str:
    """Neutralise cells that a spreadsheet could treat as a formula."""
    text = "" if value is None else str(value)
    if not text:
        return text
    stripped = text.lstrip(" \t\r\n")
    if stripped.startswith(FORMULA_STARTERS) or text[0] in ("\t", "\r"):
        return "'" + text
    return text


def _money(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _qty(value: Decimal | None) -> str:
    if value is None:
        return ""
    normalized = value.normalize()
    return "0" if normalized == 0 else format(normalized, "f")


def _line_amount(item: LineItem | None) -> Decimal | None:
    if item is None:
        return None
    if item.line_total is not None:
        return item.line_total
    if item.quantity is not None and item.unit_price is not None:
        return item.quantity * item.unit_price
    return None


def _row_cells(row: MatchRow) -> list[str]:
    po = row.po_item
    invoice = row.invoice_item
    display_name = (po.name if po else "") or (invoice.name if invoice else "")
    po_amount = _line_amount(po)
    invoice_amount = _line_amount(invoice)
    difference = invoice_amount - po_amount if po_amount is not None and invoice_amount is not None else None
    return [
        STATUS_LABELS.get(row.status, row.status),
        display_name,
        _qty(po.quantity) if po else "",
        _qty(invoice.quantity) if invoice else "",
        _money(po.unit_price) if po else "",
        _money(invoice.unit_price) if invoice else "",
        _money(po_amount),
        _money(invoice_amount),
        _money(difference),
        row.reason,
    ]


def build_csv(po: DocumentData, invoice: DocumentData, result: ComparisonResult) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow([escape_csv_cell(header) for header in HEADERS])
    for row in result.rows:
        writer.writerow([escape_csv_cell(cell) for cell in _row_cells(row)])

    summary = result.summary
    summary_reason = f"Status: {summary.status}."
    if summary.issues:
        summary_reason += " " + " ".join(summary.issues)
    else:
        summary_reason += " No differences found."
    total_cells = [
        "Summary",
        "TOTAL",
        "",
        "",
        "",
        "",
        _money(po.total),
        _money(invoice.total),
        _money(summary.total_discrepancy),
        summary_reason,
    ]
    writer.writerow([escape_csv_cell(cell) for cell in total_cells])
    return "\ufeff" + buffer.getvalue()
