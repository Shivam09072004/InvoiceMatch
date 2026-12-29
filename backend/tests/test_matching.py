from __future__ import annotations

from decimal import Decimal

from conftest import parse_sample

from app.matching import (
    compare_documents,
    extract_variants,
    name_similarity,
    pair_key,
    variant_conflict,
    variant_conflict_detail,
)
from app.schemas import DocumentData, LineItem


def make_doc(
    doc_type: str,
    items: list[tuple[str, str | None, str | None, str | None]],
    *,
    total: str | None,
    tax: str | None = "0.00",
    discount: str | None = "0.00",
    supplier: str | None = "Acme Traders Pvt Ltd",
    number: str | None = "DOC-1",
    date: str | None = "2026-01-15",
    currency: str | None = "INR",
) -> DocumentData:
    return DocumentData(
        document_type=doc_type,  # type: ignore[arg-type]
        supplier=supplier,
        number=number,
        date=date,
        currency=currency,
        items=[
            LineItem(name=name, quantity=qty, unit_price=price, line_total=line_total)
            for name, qty, price, line_total in items
        ],
        tax=tax,
        discount=discount,
        total=total,
    )


def po_standard():
    return parse_sample("po_standard.pdf", "purchase_order")


def test_expected_case_price_difference():
    result = compare_documents(po_standard(), parse_sample("invoice_price_diff.pdf", "invoice"))
    summary = result.summary

    assert summary.items_matched == 2
    assert summary.price_differences == 1
    assert summary.quantity_differences == 0
    assert summary.missing_items == 0
    assert summary.extra_items == 0
    assert summary.fuzzy_pending == 0
    assert summary.total_discrepancy == Decimal("2000.00")
    assert summary.status == "Review required"
    assert summary.invoice_total_mismatch is False
    assert summary.po_total_mismatch is False
    assert summary.missing_values == 0

    assert [row.status for row in result.rows] == ["matched", "matched"]
    shirts = result.rows[0]
    assert shirts.po_item.name == "Shirts"
    assert shirts.invoice_item.name == "Shirts"
    assert len(shirts.differences) == 1
    diff = shirts.differences[0]
    assert diff.field == "unit_price"
    assert diff.po_value == Decimal("200.00")
    assert diff.invoice_value == Decimal("220.00")
    assert diff.delta == Decimal("20.00")
    assert diff.line_impact == Decimal("2000.00")
    assert "Unit price differs" in diff.reason

    jeans = result.rows[1]
    assert jeans.differences == []
    assert jeans.reason == "Exact name match."

    issues = " ".join(summary.issues)
    assert "Unit price differs" in issues
    assert "Total discrepancy" in issues
    assert "2000.00" in issues


def test_identical_documents_match():
    result = compare_documents(po_standard(), parse_sample("invoice_identical.pdf", "invoice"))
    summary = result.summary
    assert summary.items_matched == 2
    assert summary.price_differences == 0
    assert summary.quantity_differences == 0
    assert summary.missing_items == 0
    assert summary.extra_items == 0
    assert summary.total_discrepancy == Decimal("0.00")
    assert summary.status == "Matched"
    assert summary.issues == []


def test_missing_item_on_invoice():
    result = compare_documents(po_standard(), parse_sample("invoice_missing_item.pdf", "invoice"))
    summary = result.summary
    assert summary.items_matched == 1
    assert summary.price_differences == 0
    assert summary.quantity_differences == 0
    assert summary.missing_items == 1
    assert summary.extra_items == 0
    assert summary.total_discrepancy == Decimal("-25000.00")
    assert summary.status == "Review required"

    missing_rows = [row for row in result.rows if row.status == "missing_in_invoice"]
    assert len(missing_rows) == 1
    assert missing_rows[0].po_item.name == "Jeans"
    assert "missing from the invoice" in missing_rows[0].reason
    assert any("Missing item on invoice: 'Jeans'" in issue for issue in summary.issues)


def test_extra_item_on_invoice():
    result = compare_documents(po_standard(), parse_sample("invoice_extra_item.pdf", "invoice"))
    summary = result.summary
    assert summary.items_matched == 2
    assert summary.price_differences == 0
    assert summary.quantity_differences == 0
    assert summary.missing_items == 0
    assert summary.extra_items == 1
    assert summary.total_discrepancy == Decimal("1000.00")
    assert summary.status == "Review required"

    extra_rows = [row for row in result.rows if row.status == "extra_in_invoice"]
    assert len(extra_rows) == 1
    assert extra_rows[0].invoice_item.name == "Cap"
    assert extra_rows[0].invoice_item.quantity == Decimal("10")
    assert extra_rows[0].invoice_item.unit_price == Decimal("100.00")
    assert "not on the purchase order" in extra_rows[0].reason
    assert any("Extra item on invoice: 'Cap'" in issue for issue in summary.issues)


def test_fuzzy_match_needs_confirm_or_reject():
    po = parse_sample("po_fuzzy.pdf", "purchase_order")
    invoice = parse_sample("invoice_fuzzy.pdf", "invoice")

    pending = compare_documents(po, invoice)
    assert len(pending.rows) == 1
    row = pending.rows[0]
    assert row.status == "fuzzy_pending"
    assert row.similarity is not None and row.similarity >= 0.78
    assert row.po_item.name == "Formal Shirt"
    assert row.invoice_item.name == "Formal Shirts"
    assert "Confirm or reject" in row.reason
    assert pending.summary.items_matched == 0
    assert pending.summary.fuzzy_pending == 1
    assert pending.summary.missing_items == 0
    assert pending.summary.extra_items == 0
    assert pending.summary.status == "Review required"
    assert any("needs a decision" in issue for issue in pending.summary.issues)

    key = pair_key(row.po_item.id, row.invoice_item.id)

    confirmed = compare_documents(po, invoice, {key: "confirm"})
    assert confirmed.rows[0].status == "fuzzy_confirmed"
    assert confirmed.summary.items_matched == 1
    assert confirmed.summary.fuzzy_pending == 0
    assert confirmed.summary.price_differences == 0
    assert confirmed.summary.quantity_differences == 0
    assert confirmed.summary.total_discrepancy == Decimal("0.00")
    assert confirmed.summary.status == "Matched"
    assert confirmed.summary.issues == []
    assert confirmed.decisions == {key: "confirm"}

    rejected = compare_documents(po, invoice, {key: "reject"})
    assert [r.status for r in rejected.rows] == ["missing_in_invoice", "extra_in_invoice"]
    assert rejected.summary.items_matched == 0
    assert rejected.summary.fuzzy_pending == 0
    assert rejected.summary.missing_items == 1
    assert rejected.summary.extra_items == 1
    assert rejected.summary.status == "Review required"
    assert "rejected" in rejected.rows[0].reason
    assert "rejected" in rejected.rows[1].reason


def test_variant_capacity_is_never_matched():
    assert extract_variants("Portable SSD 32GB") == {"capacity": "32gb"}
    assert extract_variants("Portable SSD 64GB") == {"capacity": "64gb"}
    assert variant_conflict("Portable SSD 32GB", "Portable SSD 64GB")
    detail = variant_conflict_detail("Portable SSD 32GB", "Portable SSD 64GB")
    assert detail == "capacity: 32gb vs 64gb"
    assert name_similarity("Portable SSD 32GB", "Portable SSD 64GB") >= 0.78  # would fuzzy-match without the guard

    result = compare_documents(po_standard() if False else parse_sample("po_variant_capacity.pdf", "purchase_order"), parse_sample("invoice_variant_capacity.pdf", "invoice"))
    assert result.summary.items_matched == 0
    assert result.summary.fuzzy_pending == 0
    assert result.summary.missing_items == 1
    assert result.summary.extra_items == 1
    assert result.summary.status == "Review required"
    assert all(row.status in ("missing_in_invoice", "extra_in_invoice") for row in result.rows)
    reasons = " ".join(row.reason for row in result.rows)
    assert "different variant" in reasons
    assert "capacity: 32gb vs 64gb" in reasons
    # Even a "confirm" decision cannot force a variant mismatch together.
    key = pair_key(result.rows[0].po_item.id, result.rows[1].invoice_item.id)
    forced = compare_documents(parse_sample("po_variant_capacity.pdf", "purchase_order"), parse_sample("invoice_variant_capacity.pdf", "invoice"), {key: "confirm"})
    assert forced.summary.items_matched == 0


def test_variant_size_is_never_matched():
    assert extract_variants("Cotton Shirt Size M") == {"size": "m"}
    assert extract_variants("Cotton Shirt Size L") == {"size": "l"}
    assert variant_conflict("Cotton Shirt Size M", "Cotton Shirt Size L")
    assert variant_conflict_detail("Cotton Shirt Size M", "Cotton Shirt Size L") == "size: m vs l"
    assert not variant_conflict("Cotton Shirt Size M", "Cotton Shirt Size M")
    assert extract_variants("T-Shirt XL") == {"size": "xl"}

    result = compare_documents(parse_sample("po_variant_size.pdf", "purchase_order"), parse_sample("invoice_variant_size.pdf", "invoice"))
    assert result.summary.items_matched == 0
    assert result.summary.fuzzy_pending == 0
    assert result.summary.missing_items == 1
    assert result.summary.extra_items == 1
    assert result.summary.status == "Review required"
    reasons = " ".join(row.reason for row in result.rows)
    assert "size: m vs l" in reasons


def test_wrong_invoice_total_is_flagged():
    result = compare_documents(po_standard(), parse_sample("invoice_wrong_total.pdf", "invoice"))
    summary = result.summary
    assert summary.items_matched == 2
    assert summary.price_differences == 0
    assert summary.quantity_differences == 0
    assert summary.invoice_total_mismatch is True
    assert summary.po_total_mismatch is False
    assert summary.total_discrepancy == Decimal("5000.00")
    assert summary.status == "Review required"
    invoice_issue = next(issue for issue in summary.issues if "invoice total is wrong" in issue)
    assert "50000.00" in invoice_issue
    assert "45000.00" in invoice_issue
    assert "+5000.00" in invoice_issue


def test_missing_values_are_marked_for_review():
    result = compare_documents(parse_sample("po_missing_fields.pdf", "purchase_order"), parse_sample("invoice_missing_item.pdf", "invoice"))
    summary = result.summary
    assert summary.status == "Review required"
    assert summary.missing_values == 5  # supplier, date, tax, discount, line_total
    assert any("Missing values on the purchase order (not guessed)" in issue for issue in summary.issues)
    assert any("line 'Shirts': line_total" in issue for issue in summary.issues)
    assert summary.po_total_mismatch is False  # cannot verify, so not called wrong
    assert any("tax or discount is missing" in issue for issue in summary.issues)


def test_quantity_difference_only():
    po = make_doc("purchase_order", [("Shirts", "100", "200.00", "20000.00")], total="20000.00")
    invoice = make_doc("invoice", [("Shirts", "90", "200.00", "18000.00")], total="18000.00")
    result = compare_documents(po, invoice)
    summary = result.summary
    assert summary.items_matched == 1
    assert summary.price_differences == 0
    assert summary.quantity_differences == 1
    assert summary.total_discrepancy == Decimal("-2000.00")
    assert summary.status == "Review required"
    diff = result.rows[0].differences[0]
    assert diff.field == "quantity"
    assert diff.delta == Decimal("-10")
    assert diff.line_impact == Decimal("-2000.00")
    assert "Quantity differs" in diff.reason
    assert result.rows[0].differences == [diff]  # line total difference is implied, not double counted


def test_price_and_quantity_differences_together():
    po = make_doc("purchase_order", [("Shirts", "10", "100.00", "1000.00")], total="1000.00")
    invoice = make_doc("invoice", [("Shirts", "8", "110.00", "880.00")], total="880.00")
    result = compare_documents(po, invoice)
    fields = {diff.field for diff in result.rows[0].differences}
    assert fields == {"quantity", "unit_price"}
    assert result.summary.quantity_differences == 1
    assert result.summary.price_differences == 1
    assert result.summary.total_discrepancy == Decimal("-120.00")


def test_line_total_difference_with_same_quantity_and_price():
    po = make_doc("purchase_order", [("Shirts", "10", "100.00", "1000.00")], total="1000.00")
    invoice = make_doc("invoice", [("Shirts", "10", "100.00", "1050.00")], total="1050.00", supplier="Acme Traders Pvt Ltd", number="INV-9")
    result = compare_documents(po, invoice)
    assert result.rows[0].differences[0].field == "line_total"
    assert result.summary.price_differences == 1
    assert result.summary.quantity_differences == 0
    assert result.summary.line_total_differences == 1
    assert result.summary.status == "Review required"


def test_decimal_money_is_exact():
    po = make_doc(
        "purchase_order",
        [("Pen", "1", "0.10", "0.10"), ("Pencil", "1", "0.20", "0.20")],
        total="0.30",
    )
    invoice = make_doc(
        "invoice",
        [("Pen", "1", "0.10", "0.10"), ("Pencil", "1", "0.20", "0.20")],
        total="0.30",
    )
    result = compare_documents(po, invoice)
    assert result.summary.po_calculated_total == Decimal("0.30")
    assert result.summary.invoice_calculated_total == Decimal("0.30")
    assert result.summary.status == "Matched"
    assert result.summary.issues == []

    po_other = make_doc("purchase_order", [("Pen", "3", "0.10", "0.30")], total="0.30")
    invoice_other = make_doc("invoice", [("Pen", "3", "0.30", "0.90")], total="0.90")
    other = compare_documents(po_other, invoice_other)
    assert other.rows[0].differences[0].delta == Decimal("0.20")
    assert other.rows[0].differences[0].line_impact == Decimal("0.60")


def test_editing_values_and_lines_changes_result():
    po = parse_sample("po_standard.pdf", "purchase_order")
    invoice = parse_sample("invoice_price_diff.pdf", "invoice")
    invoice.items[0].unit_price = Decimal("200.00")
    invoice.items[0].line_total = Decimal("20000.00")
    invoice.total = Decimal("45000.00")
    fixed = compare_documents(po, invoice)
    assert fixed.summary.status == "Matched"
    assert fixed.summary.price_differences == 0

    invoice.items.pop(1)  # remove Jeans
    invoice.items.append(LineItem(name="Cap", quantity=Decimal("10"), unit_price=Decimal("100.00"), line_total=Decimal("1000.00")))
    changed = compare_documents(po, invoice)
    assert changed.summary.missing_items == 1
    assert changed.summary.extra_items == 1
    assert changed.summary.items_matched == 1
    assert changed.summary.status == "Review required"
