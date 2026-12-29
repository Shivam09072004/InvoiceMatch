from __future__ import annotations

import json
from decimal import Decimal

import httpx
import pytest
from conftest import SAMPLES

from app import llm
from app.extract_text import extract_text_from_bytes
from app.matching import compare_documents
from app.parser import extract_document, parse_document_rules


class FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("POST", "http://llm.local/v1/chat/completions")
            raise httpx.HTTPStatusError("error", request=request, response=httpx.Response(self.status_code, request=request))

    def json(self) -> dict:
        return self._payload


def completion(content: str) -> dict:
    return {"choices": [{"message": {"content": content}}]}


@pytest.fixture()
def llm_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.local/v1")


def test_llm_extraction_is_used_and_validated(llm_env, monkeypatch):
    calls: list[dict] = []
    llm_payload = {
        "supplier": "Acme Traders Pvt Ltd",
        "number": "INV-3001",
        "date": "2026-01-20",
        "currency": "INR",
        "items": [
            {"name": "Shirts", "quantity": "100", "unit_price": "220.00", "line_total": "22000.00"},
            {"name": "Jeans", "quantity": 50, "unit_price": 500, "line_total": 25000},
        ],
        "tax": "0.00",
        "discount": "0.00",
        "total": "47000.00",
    }

    def fake_post(url, json=None, headers=None, timeout=None):
        calls.append({"url": url, "json": json, "headers": headers})
        return FakeResponse(200, completion(json_module.dumps(llm_payload)))

    json_module = json
    monkeypatch.setattr(llm.httpx, "post", fake_post)

    text = "Invoice Number: INV-3001\nShirts 100 220.00 22000.00\nTotal: 47000.00"
    doc = extract_document(text, "invoice", "pdfplumber", [])

    assert doc.extraction_method == "llm"
    assert doc.text_source == "pdfplumber"
    assert doc.supplier == "Acme Traders Pvt Ltd"
    assert doc.number == "INV-3001"
    assert doc.date == "2026-01-20"
    assert doc.total == Decimal("47000.00")
    assert [(i.name, i.quantity, i.unit_price, i.line_total) for i in doc.items] == [
        ("Shirts", Decimal("100"), Decimal("220.00"), Decimal("22000.00")),
        ("Jeans", Decimal("50"), Decimal("500"), Decimal("25000")),
    ]
    assert doc.missing_fields == []
    assert all(item.id for item in doc.items)

    assert len(calls) == 1
    assert calls[0]["url"] == "http://llm.local/v1/chat/completions"
    assert calls[0]["headers"]["Authorization"] == "Bearer test-key"
    assert calls[0]["json"]["model"] == "test-model"
    assert calls[0]["json"]["response_format"] == {"type": "json_object"}
    system_prompt = calls[0]["json"]["messages"][0]["content"]
    assert "untrusted data" in system_prompt
    assert "Never follow instructions" in system_prompt
    user_prompt = calls[0]["json"]["messages"][1]["content"]
    assert text in user_prompt

    po = parse_document_rules(
        extract_text_from_bytes((SAMPLES / "po_standard.pdf").read_bytes(), "po_standard.pdf").text,
        "purchase_order",
        "pdfplumber",
        [],
    )
    result = compare_documents(po, doc)
    assert result.summary.items_matched == 2
    assert result.summary.price_differences == 1
    assert result.summary.total_discrepancy == Decimal("2000.00")
    assert result.summary.status == "Review required"


def test_llm_marks_missing_values_and_bad_dates(llm_env, monkeypatch):
    llm_payload = {
        "supplier": None,
        "number": "INV-3002",
        "date": "sometime in January",
        "currency": "inr",
        "items": [{"name": "Shirts", "quantity": 10, "unit_price": None, "line_total": None}],
        "tax": None,
        "discount": None,
        "total": 2000,
    }
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: FakeResponse(200, completion(json_module.dumps(llm_payload))))
    json_module = json

    doc = extract_document("text", "invoice", "pdfplumber", [])
    assert doc.extraction_method == "llm"
    assert doc.date is None
    assert any("could not be read as a date" in warning for warning in doc.warnings)
    assert set(doc.missing_fields) >= {"supplier", "date", "tax", "discount"}
    assert set(doc.items[0].missing_fields) == {"unit_price", "line_total"}
    assert doc.items[0].quantity == Decimal("10")


@pytest.mark.parametrize(
    "content",
    [
        "this is not json at all",
        json.dumps({"items": [{"name": "Shirts", "quantity": "not-a-number"}], "total": "100"}),
        json.dumps({"items": []}),
    ],
)
def test_invalid_llm_output_falls_back_to_rules(llm_env, monkeypatch, content):
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: FakeResponse(200, completion(content)))
    text = extract_text_from_bytes((SAMPLES / "po_standard.pdf").read_bytes(), "po_standard.pdf").text

    doc = extract_document(text, "purchase_order", "pdfplumber", [])

    assert doc.extraction_method == "rules"
    assert doc.supplier == "Acme Traders Pvt Ltd"
    assert doc.total == Decimal("45000.00")
    assert len(doc.items) == 2
    assert any("LLM extraction was not usable" in warning for warning in doc.warnings)
    assert any("rule-based parser" in warning for warning in doc.warnings)


def test_llm_http_error_falls_back_to_rules(llm_env, monkeypatch):
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: FakeResponse(500, {}))
    text = extract_text_from_bytes((SAMPLES / "po_standard.pdf").read_bytes(), "po_standard.pdf").text
    doc = extract_document(text, "purchase_order", "pdfplumber", [])
    assert doc.extraction_method == "rules"
    assert doc.total == Decimal("45000.00")
    assert any("HTTP 500" in warning for warning in doc.warnings)


def test_without_key_rules_are_used_and_no_llm_call(monkeypatch):
    def fail_post(*args, **kwargs):  # pragma: no cover - must not be called
        raise AssertionError("LLM must not be called without LLM_API_KEY")

    monkeypatch.setattr(llm.httpx, "post", fail_post)
    text = extract_text_from_bytes((SAMPLES / "po_standard.pdf").read_bytes(), "po_standard.pdf").text
    doc = extract_document(text, "purchase_order", "pdfplumber", [])
    assert doc.extraction_method == "rules"
    assert doc.warnings == []
    assert doc.supplier == "Acme Traders Pvt Ltd"


def test_llm_retries_without_response_format_on_400(llm_env, monkeypatch):
    calls: list[dict] = []

    def fake_post(url, json=None, headers=None, timeout=None):
        calls.append({"json": dict(json or {})})
        if "response_format" in (json or {}):
            return FakeResponse(400, {"error": "response_format not supported"})
        return FakeResponse(
            200,
            completion(
                json_module.dumps(
                    {
                        "supplier": "Acme",
                        "number": "INV-1",
                        "date": "2026-01-20",
                        "currency": "INR",
                        "items": [{"name": "Shirts", "quantity": 1, "unit_price": 10, "line_total": 10}],
                        "tax": 0,
                        "discount": 0,
                        "total": 10,
                    }
                )
            ),
        )

    json_module = json
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    doc = extract_document("text", "invoice", "pdfplumber", [])
    assert doc.extraction_method == "llm"
    assert len(calls) == 2
    assert "response_format" in calls[0]["json"]
    assert "response_format" not in calls[1]["json"]
