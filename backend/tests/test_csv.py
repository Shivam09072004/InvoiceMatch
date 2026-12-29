from __future__ import annotations

import csv
import io

from conftest import parse_sample

from app.csv_export import HEADERS, build_csv, escape_csv_cell
from app.matching import compare_documents
from app.schemas import DocumentData, LineItem


def read_csv(text: str) -> list[list[str]]:
    assert text.startswith("\ufeff")
    return list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))


def test_export_csv_has_original_invoiced_and_reason():
    po = parse_sample("po_standard.pdf", "purchase_order")
    invoice = parse_sample("invoice_price_diff.pdf", "invoice")
    result = compare_documents(po, invoice)
    rows = read_csv(build_csv(po, invoice, result))

    assert rows[0] == HEADERS
    assert len(rows) == 4  # header + 2 items + summary

    shirts = rows[1]
    record = dict(zip(HEADERS, shirts))
    assert record["status"] == "Matched"
    assert record["item"] == "Shirts"
    assert record["po_quantity"] == "100"
    assert record["invoice_quantity"] == "100"
    assert record["po_unit_price"] == "200.00"
    assert record["invoice_unit_price"] == "220.00"
    assert record["original_amount"] == "20000.00"
    assert record["invoiced_amount"] == "22000.00"
    assert record["difference"] == "2000.00"
    assert "Unit price differs" in record["reason"]
    assert "PO 200.00" in record["reason"]

    jeans = dict(zip(HEADERS, rows[2]))
    assert jeans["item"] == "Jeans"
    assert jeans["original_amount"] == "25000.00"
    assert jeans["invoiced_amount"] == "25000.00"
    assert jeans["difference"] == "0.00"
    assert jeans["reason"] == "Exact name match."

    summary = dict(zip(HEADERS, rows[3]))
    assert summary["status"] == "Summary"
    assert summary["item"] == "TOTAL"
    assert summary["original_amount"] == "45000.00"
    assert summary["invoiced_amount"] == "47000.00"
    assert summary["difference"] == "2000.00"
    assert summary["reason"].startswith("Status: Review required.")
    assert "Total discrepancy" in summary["reason"]


def test_export_csv_escapes_spreadsheet_formulas():
    po = DocumentData(
        document_type="purchase_order",
        supplier="Acme",
        number="PO-1",
        date="2026-01-15",
        items=[
            LineItem(name="=SUM(A1:A2)", quantity="1", unit_price="100.00", line_total="100.00"),
            LineItem(name="+cmd|' /C calc'!A0", quantity="1", unit_price="50.00", line_total="50.00"),
        ],
        tax="0.00",
        discount="0.00",
        total="150.00",
    )
    invoice = DocumentData(
        document_type="invoice",
        supplier="Acme",
        number="INV-1",
        date="2026-01-15",
        items=[
            LineItem(name="=SUM(A1:A2)", quantity="1", unit_price="90.00", line_total="90.00"),
            LineItem(name="+cmd|' /C calc'!A0", quantity="1", unit_price="50.00", line_total="50.00"),
            LineItem(name="@evil", quantity="1", unit_price="10.00", line_total="10.00"),
        ],
        tax="0.00",
        discount="0.00",
        total="150.00",
    )
    result = compare_documents(po, invoice)
    rows = read_csv(build_csv(po, invoice, result))
    records = [dict(zip(HEADERS, row)) for row in rows[1:]]

    shirts = records[0]
    assert shirts["item"] == "'=SUM(A1:A2)"
    assert shirts["difference"] == "'-10.00"  # negative amount is also neutralised

    cmd = records[1]
    assert cmd["item"] == "'+cmd|' /C calc'!A0"

    evil = records[2]
    assert evil["status"] == "Extra on invoice"
    assert evil["item"] == "'@evil"

    # No cell in the exported file starts with a raw formula starter.
    for row in rows:
        for cell in row:
            assert not cell.startswith(("=", "+", "-", "@")), cell
            assert not cell.startswith(("\t", "\r")), cell


def test_escape_csv_cell_rules():
    assert escape_csv_cell("=1+1") == "'=1+1"
    assert escape_csv_cell("+1") == "'+1"
    assert escape_csv_cell("-2000.00") == "'-2000.00"
    assert escape_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert escape_csv_cell("\t=cmd") == "'\t=cmd"
    assert escape_csv_cell("\r=cmd") == "'\r=cmd"
    assert escape_csv_cell(" =1") == "' =1"
    assert escape_csv_cell("Shirts 100") == "Shirts 100"
    assert escape_csv_cell("1+1") == "1+1"
    assert escape_csv_cell(None) == ""
    assert escape_csv_cell(2000) == "2000"
    assert escape_csv_cell("O'Brien & Co") == "O'Brien & Co"
