from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.extract_text import extract_text_from_bytes
from app.parser import parse_document_rules
from app.schemas import DocumentData

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def parse_sample(filename: str, doc_type: str) -> DocumentData:
    data = (SAMPLES / filename).read_bytes()
    result = extract_text_from_bytes(data, filename)
    return parse_document_rules(result.text, doc_type, result.method, result.warnings)


@pytest.fixture(autouse=True)
def no_llm_key(monkeypatch):
    """Tests must not call a real LLM even when a local .env has a key."""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("INVOICEMATCH_DB", str(tmp_path / "test.db"))
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
