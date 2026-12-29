from __future__ import annotations

from decimal import Decimal

import pytest
from conftest import SAMPLES, parse_sample

from app.extract_text import OCR_WARNING, ExtractionError, extract_text_from_bytes
from app.parser import parse_date


def test_standard_po_is_parsed_exactly():
    doc = parse_sample("po_standard.pdf", "purchase_order")
    assert doc.extraction_method == "rules"
    assert doc.text_source == "pdfplumber"
    assert doc.warnings == []
    assert doc.supplier == "Acme Traders Pvt Ltd"
    assert doc.number == "PO-1001"
    assert doc.date == "2026-01-15"
    assert doc.currency == "INR"
    assert doc.tax == Decimal("0.00")
    assert doc.discount == Decimal("0.00")
    assert doc.total == Decimal("45000.00")
    assert doc.missing_fields == []
    assert [(i.name, i.quantity, i.unit_price, i.line_total) for i in doc.items] == [
        ("Shirts", Decimal("100"), Decimal("200.00"), Decimal("20000.00")),
        ("Jeans", Decimal("50"), Decimal("500.00"), Decimal("25000.00")),
    ]
    assert all(not item.missing_fields for item in doc.items)


def test_standard_invoice_is_parsed_exactly():
    doc = parse_sample("invoice_price_diff.pdf", "invoice")
    assert doc.number == "INV-2001"
    assert doc.date == "2026-01-20"
    assert doc.total == Decimal("47000.00")
    assert doc.items[0].name == "Shirts"
    assert doc.items[0].quantity == Decimal("100")
    assert doc.items[0].unit_price == Decimal("220.00")
    assert doc.items[0].line_total == Decimal("22000.00")
    assert doc.items[1].name == "Jeans"
    assert doc.items[1].line_total == Decimal("25000.00")


def test_missing_values_are_marked_and_not_guessed():
    doc = parse_sample("po_missing_fields.pdf", "purchase_order")
    assert doc.number == "PO-1005"
    assert doc.supplier is None
    assert doc.date is None
    assert doc.currency is None
    assert doc.tax is None
    assert doc.discount is None
    for field in ("supplier", "date", "tax", "discount"):
        assert field in doc.missing_fields
    assert doc.total == Decimal("20000.00")
    assert len(doc.items) == 1
    item = doc.items[0]
    assert item.name == "Shirts"
    assert item.quantity == Decimal("100")
    assert item.unit_price == Decimal("200.00")
    assert item.line_total is None
    assert "line_total" in item.missing_fields


def test_missing_items_list_is_flagged():
    from app.parser import parse_document_rules

    doc = parse_document_rules(
        "PURCHASE ORDER\nSupplier: Acme\nPO Number: PO-9\nDate: 2026-01-15\nTax: 0.00\nDiscount: 0.00\nTotal: 0.00\n",
        "purchase_order",
        "pdfplumber",
        [],
    )
    assert doc.items == []
    assert "items" in doc.missing_fields


@pytest.mark.parametrize("filename", ["invoice_image.png", "invoice_image.jpg", "invoice_scanned.pdf"])
def test_ocr_sources_parse_and_warn(filename):
    data = (SAMPLES / filename).read_bytes()
    result = extract_text_from_bytes(data, filename)
    assert result.method == "ocr"
    assert result.warnings == [OCR_WARNING]
    assert "rupee" in OCR_WARNING.lower()
    assert "extra digit" in OCR_WARNING.lower()

    from app.parser import parse_document_rules

    doc = parse_document_rules(result.text, "invoice", result.method, result.warnings)
    assert doc.text_source == "ocr"
    assert doc.warnings == [OCR_WARNING]
    assert doc.supplier == "Acme Traders Pvt Ltd"
    assert doc.number == "INV-2009"
    assert doc.date == "2026-01-20"
    assert doc.total == Decimal("47000.00")
    assert len(doc.items) == 2
    assert doc.items[0].quantity == Decimal("100")
    assert doc.items[0].unit_price == Decimal("220.00")
    assert doc.items[0].line_total == Decimal("22000.00")
    assert doc.items[1].name == "Jeans"
    assert doc.items[1].line_total == Decimal("25000.00")
    assert doc.missing_fields == []


def test_bad_pdf_raises_clear_error():
    data = (SAMPLES / "bad.pdf").read_bytes()
    with pytest.raises(ExtractionError) as excinfo:
        extract_text_from_bytes(data, "bad.pdf")
    assert "PDF" in str(excinfo.value)


def test_text_file_renamed_to_pdf_is_rejected():
    with pytest.raises(ExtractionError, match="not a valid PDF"):
        extract_text_from_bytes(b"Supplier: ACME\nTotal: 100", "fake.pdf")


def test_bad_image_raises_clear_error():
    with pytest.raises(ExtractionError, match="image file"):
        extract_text_from_bytes(b"this is not an image", "broken.png")


def test_unsupported_extension_is_rejected():
    with pytest.raises(ExtractionError, match="Unsupported file type"):
        extract_text_from_bytes(b"hello", "notes.txt")


def test_empty_file_is_rejected():
    with pytest.raises(ExtractionError, match="empty"):
        extract_text_from_bytes(b"", "empty.pdf")


def test_date_parsing_formats():
    assert parse_date("2026-01-15") == "2026-01-15"
    assert parse_date("15/01/2026") == "2026-01-15"
    assert parse_date("15-01-2026") == "2026-01-15"
    assert parse_date("15 Jan 2026") == "2026-01-15"
    assert parse_date("January 15, 2026") == "2026-01-15"
    assert parse_date("not a date") is None
    assert parse_date(None) is None
