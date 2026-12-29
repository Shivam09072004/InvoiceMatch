from __future__ import annotations

import csv
import io
from decimal import Decimal
from pathlib import Path

from conftest import SAMPLES

MAX_BYTES = 8 * 1024 * 1024


def sample_file(name: str) -> tuple[str, bytes, str]:
    if name.endswith(".pdf"):
        mime = "application/pdf"
    elif name.endswith(".png"):
        mime = "image/png"
    elif name.endswith((".jpg", ".jpeg")):
        mime = "image/jpeg"
    else:
        mime = "application/octet-stream"
    return (name, (SAMPLES / name).read_bytes(), mime)


def upload(client, po_name: str, invoice_name: str):
    return client.post(
        "/api/compare",
        files={"po_file": sample_file(po_name), "invoice_file": sample_file(invoice_name)},
    )


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["llm_enabled"] is False
    assert body["max_file_size_bytes"] == MAX_BYTES
    assert "ocr_available" in body


def test_upload_expected_case_history_and_csv(client):
    response = upload(client, "po_standard.pdf", "invoice_price_diff.pdf")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["comparison_id"]
    assert body["po_filename"] == "po_standard.pdf"
    assert body["invoice_filename"] == "invoice_price_diff.pdf"
    assert body["po"]["total"] == "45000.00"
    assert body["invoice"]["total"] == "47000.00"
    assert body["invoice"]["text_source"] == "pdfplumber"

    summary = body["result"]["summary"]
    assert summary["items_matched"] == 2
    assert summary["price_differences"] == 1
    assert summary["quantity_differences"] == 0
    assert summary["missing_items"] == 0
    assert summary["extra_items"] == 0
    assert summary["total_discrepancy"] == "2000.00"
    assert summary["status"] == "Review required"
    assert [row["status"] for row in body["result"]["rows"]] == ["matched", "matched"]

    comparison_id = body["comparison_id"]

    history = client.get("/api/history")
    assert history.status_code == 200
    items = history.json()
    assert len(items) == 1
    assert items[0]["comparison_id"] == comparison_id
    assert items[0]["status"] == "Review required"
    assert items[0]["total_discrepancy"] == "2000.00"
    assert items[0]["po_number"] == "PO-1001"
    assert items[0]["invoice_number"] == "INV-2001"

    stored = client.get(f"/api/history/{comparison_id}")
    assert stored.status_code == 200
    assert stored.json()["result"]["summary"]["total_discrepancy"] == "2000.00"

    export = client.get(f"/api/history/{comparison_id}/export.csv")
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert "attachment" in export.headers["content-disposition"]
    text = export.content.decode("utf-8")
    assert text.startswith("\ufeff")
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    headers = rows[0]
    assert "original_amount" in headers and "invoiced_amount" in headers and "reason" in headers
    shirts = dict(zip(headers, rows[1]))
    assert shirts["item"] == "Shirts"
    assert shirts["original_amount"] == "20000.00"
    assert shirts["invoiced_amount"] == "22000.00"
    assert "Unit price differs" in shirts["reason"]
    summary_row = dict(zip(headers, rows[-1]))
    assert summary_row["item"] == "TOTAL"
    assert summary_row["original_amount"] == "45000.00"
    assert summary_row["invoiced_amount"] == "47000.00"
    assert summary_row["difference"] == "2000.00"


def test_rerun_after_edit_fixes_difference(client):
    body = upload(client, "po_standard.pdf", "invoice_price_diff.pdf").json()
    invoice = body["invoice"]
    invoice["items"][0]["unit_price"] = "200.00"
    invoice["items"][0]["line_total"] = "20000.00"
    invoice["total"] = "45000.00"

    response = client.post(
        "/api/compare/rerun",
        json={
            "comparison_id": body["comparison_id"],
            "po": body["po"],
            "invoice": invoice,
            "decisions": {},
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["comparison_id"] == body["comparison_id"]
    assert updated["created_at"] == body["created_at"]
    summary = updated["result"]["summary"]
    assert summary["items_matched"] == 2
    assert summary["price_differences"] == 0
    assert summary["total_discrepancy"] == "0.00"
    assert summary["status"] == "Matched"
    assert summary["issues"] == []

    history = client.get("/api/history").json()
    assert len(history) == 1
    assert history[0]["status"] == "Matched"


def test_rerun_add_remove_lines_and_csv_formula_escape(client):
    body = upload(client, "po_standard.pdf", "invoice_identical.pdf").json()
    invoice = body["invoice"]
    invoice["items"] = [item for item in invoice["items"] if item["name"] != "Jeans"]
    invoice["items"].append(
        {
            "id": "new-line-1",
            "name": "=1+1",
            "quantity": "2",
            "unit_price": "50.00",
            "line_total": "100.00",
            "missing_fields": [],
        }
    )
    invoice["total"] = "20100.00"

    response = client.post(
        "/api/compare/rerun",
        json={"comparison_id": body["comparison_id"], "po": body["po"], "invoice": invoice, "decisions": {}},
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert result["summary"]["items_matched"] == 1
    assert result["summary"]["missing_items"] == 1
    assert result["summary"]["extra_items"] == 1
    assert result["summary"]["status"] == "Review required"

    export = client.get(f"/api/history/{body['comparison_id']}/export.csv")
    text = export.content.decode("utf-8")
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    headers = rows[0]
    records = [dict(zip(headers, row)) for row in rows[1:]]
    evil_rows = [record for record in records if "1+1" in record["item"]]
    assert len(evil_rows) == 1
    assert evil_rows[0]["status"] == "Extra on invoice"
    assert evil_rows[0]["item"] == "'=1+1"
    assert evil_rows[0]["invoiced_amount"] == "100.00"
    missing_rows = [record for record in records if record["item"] == "Jeans"]
    assert len(missing_rows) == 1
    assert missing_rows[0]["status"] == "Missing on invoice"
    assert missing_rows[0]["original_amount"] == "25000.00"
    assert missing_rows[0]["invoiced_amount"] == ""
    assert missing_rows[0]["difference"] == ""
    for row in rows:
        for cell in row:
            assert not cell.startswith(("=", "+", "-", "@")), cell


def test_rerun_missing_values_are_validated(client):
    body = upload(client, "po_standard.pdf", "invoice_identical.pdf").json()
    invoice = body["invoice"]
    invoice["items"][0]["unit_price"] = "abc"
    response = client.post(
        "/api/compare/rerun",
        json={"comparison_id": body["comparison_id"], "po": body["po"], "invoice": invoice, "decisions": {}},
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, str)
    assert "not a valid number" in detail.lower() or "valid number" in detail.lower()

    # Clearing a value is allowed and marks it for review, it is not treated as zero.
    invoice["items"][0]["unit_price"] = ""
    invoice["items"][0]["line_total"] = ""
    ok = client.post(
        "/api/compare/rerun",
        json={"comparison_id": body["comparison_id"], "po": body["po"], "invoice": invoice, "decisions": {}},
    )
    assert ok.status_code == 200, ok.text
    updated = ok.json()
    assert updated["invoice"]["items"][0]["unit_price"] is None
    assert "unit_price" in updated["invoice"]["items"][0]["missing_fields"]
    assert updated["result"]["summary"]["status"] == "Review required"
    assert updated["result"]["summary"]["missing_values"] >= 2


def test_fuzzy_confirm_and_reject_through_api(client):
    body = upload(client, "po_fuzzy.pdf", "invoice_fuzzy.pdf").json()
    summary = body["result"]["summary"]
    assert summary["status"] == "Review required"
    assert summary["fuzzy_pending"] == 1
    assert summary["items_matched"] == 0
    row = body["result"]["rows"][0]
    assert row["status"] == "fuzzy_pending"
    key = f"{row['po_item']['id']}::{row['invoice_item']['id']}"

    confirmed = client.post(
        "/api/compare/rerun",
        json={
            "comparison_id": body["comparison_id"],
            "po": body["po"],
            "invoice": body["invoice"],
            "decisions": {key: "confirm"},
        },
    )
    assert confirmed.status_code == 200, confirmed.text
    confirmed_body = confirmed.json()
    assert confirmed_body["result"]["rows"][0]["status"] == "fuzzy_confirmed"
    assert confirmed_body["result"]["summary"]["items_matched"] == 1
    assert confirmed_body["result"]["summary"]["status"] == "Matched"
    assert confirmed_body["result"]["decisions"] == {key: "confirm"}

    rejected = client.post(
        "/api/compare/rerun",
        json={
            "comparison_id": body["comparison_id"],
            "po": body["po"],
            "invoice": body["invoice"],
            "decisions": {key: "reject"},
        },
    )
    assert rejected.status_code == 200, rejected.text
    rejected_body = rejected.json()
    statuses = [r["status"] for r in rejected_body["result"]["rows"]]
    assert statuses == ["missing_in_invoice", "extra_in_invoice"]
    assert rejected_body["result"]["summary"]["items_matched"] == 0
    assert rejected_body["result"]["summary"]["missing_items"] == 1
    assert rejected_body["result"]["summary"]["extra_items"] == 1
    assert rejected_body["result"]["summary"]["status"] == "Review required"


def test_ocr_upload_returns_warning(client):
    for image_name in ("invoice_image.png", "invoice_image.jpg"):
        response = upload(client, "po_standard.pdf", image_name)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["invoice"]["text_source"] == "ocr"
        assert any("OCR" in warning and "rupee" in warning.lower() for warning in body["invoice"]["warnings"])
        summary = body["result"]["summary"]
        assert summary["items_matched"] == 2
        assert summary["price_differences"] == 1
        assert summary["total_discrepancy"] == "2000.00"
        assert summary["status"] == "Review required"

    scanned = upload(client, "po_standard.pdf", "invoice_scanned.pdf")
    assert scanned.status_code == 200, scanned.text
    assert scanned.json()["invoice"]["text_source"] == "ocr"
    assert scanned.json()["result"]["summary"]["status"] == "Review required"


def test_bad_files_return_clear_errors(client):
    # Corrupt PDF
    response = client.post(
        "/api/compare",
        files={
            "po_file": ("bad.pdf", (SAMPLES / "bad.pdf").read_bytes(), "application/pdf"),
            "invoice_file": sample_file("invoice_identical.pdf"),
        },
    )
    assert response.status_code == 422
    assert "Purchase order" in response.json()["detail"]
    assert "PDF" in response.json()["detail"]

    # Corrupt PDF as invoice
    response = client.post(
        "/api/compare",
        files={
            "po_file": sample_file("po_standard.pdf"),
            "invoice_file": ("bad.pdf", (SAMPLES / "bad.pdf").read_bytes(), "application/pdf"),
        },
    )
    assert response.status_code == 422
    assert "Invoice" in response.json()["detail"]

    # Wrong extension for PO
    response = client.post(
        "/api/compare",
        files={
            "po_file": ("po.png", b"hello", "image/png"),
            "invoice_file": sample_file("invoice_identical.pdf"),
        },
    )
    assert response.status_code == 400
    assert "unsupported file type" in response.json()["detail"]

    # Text file as invoice
    response = client.post(
        "/api/compare",
        files={
            "po_file": sample_file("po_standard.pdf"),
            "invoice_file": ("invoice.txt", b"hello", "text/plain"),
        },
    )
    assert response.status_code == 400
    assert "Invoice" in response.json()["detail"]

    # Corrupt image as invoice
    response = client.post(
        "/api/compare",
        files={
            "po_file": sample_file("po_standard.pdf"),
            "invoice_file": ("broken.png", b"not an image at all", "image/png"),
        },
    )
    assert response.status_code == 422
    assert "Invoice" in response.json()["detail"]
    assert "image" in response.json()["detail"].lower()

    # Empty file
    response = client.post(
        "/api/compare",
        files={
            "po_file": ("empty.pdf", b"", "application/pdf"),
            "invoice_file": sample_file("invoice_identical.pdf"),
        },
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"]

    # Too large (more than 8 MB)
    big = b"%PDF-1.4\n" + b"0" * MAX_BYTES
    response = client.post(
        "/api/compare",
        files={
            "po_file": ("big.pdf", big, "application/pdf"),
            "invoice_file": sample_file("invoice_identical.pdf"),
        },
    )
    assert response.status_code == 413
    assert "8 MB" in response.json()["detail"]

    # Missing upload field
    response = client.post("/api/compare", files={"po_file": sample_file("po_standard.pdf")})
    assert response.status_code == 422
    assert "invoice_file" in response.json()["detail"]

    # Nothing was saved to history by the failed requests.
    assert client.get("/api/history").json() == []


def test_history_delete(client):
    body = upload(client, "po_standard.pdf", "invoice_price_diff.pdf").json()
    comparison_id = body["comparison_id"]
    deleted = client.delete(f"/api/history/{comparison_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert client.get(f"/api/history/{comparison_id}").status_code == 404
    assert client.get(f"/api/history/{comparison_id}/export.csv").status_code == 404
    assert client.delete("/api/history/does-not-exist").status_code == 404


def test_uploaded_filename_cannot_escape_directory(client):
    response = client.post(
        "/api/compare",
        files={
            "po_file": ("../../po_standard.pdf", (SAMPLES / "po_standard.pdf").read_bytes(), "application/pdf"),
            "invoice_file": sample_file("invoice_identical.pdf"),
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["po_filename"] == "po_standard.pdf"
