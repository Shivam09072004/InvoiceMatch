"""Pydantic models shared by the API, extraction and matching layers."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

DocumentType = Literal["purchase_order", "invoice"]
RowStatus = Literal[
    "matched",
    "fuzzy_pending",
    "fuzzy_confirmed",
    "missing_in_invoice",
    "extra_in_invoice",
]
DecisionValue = Literal["confirm", "reject"]


def clean_decimal(value: Any) -> Any:
    """Parse user/LLM/pipeline number input into Decimal. Never turns junk into 0."""
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return None
        text = text.replace(",", "").replace(" ", "").replace("\u00a0", "")
        text = re.sub(r"^(?:₹|rs\.?|inr|usd|eur|gbp|\$|€|£)", "", text, flags=re.IGNORECASE)
        negative = text.startswith("(") and text.endswith(")")
        if negative:
            text = text[1:-1]
        text = re.sub(r"[₹$€£]", "", text)
        try:
            number = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"Not a valid number: {value!r}") from exc
        if not number.is_finite():
            raise ValueError(f"Not a valid number: {value!r}")
        return -number if negative else number
    if isinstance(value, bool):
        raise ValueError(f"Not a valid number: {value!r}")
    if isinstance(value, (int, float, Decimal)):
        number = Decimal(str(value))
        if not number.is_finite():
            raise ValueError(f"Not a valid number: {value!r}")
        return number
    raise ValueError(f"Not a valid number: {value!r}")


def clean_optional_text(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        return text if text else None
    return value


class LineItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=lambda: uuid4().hex)
    name: str = ""
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None
    missing_fields: list[str] = Field(default_factory=list)

    @field_validator("quantity", "unit_price", "line_total", mode="before")
    @classmethod
    def _parse_numbers(cls, value: Any) -> Any:
        return clean_decimal(value)

    @field_validator("name", mode="before")
    @classmethod
    def _parse_name(cls, value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, str):
            return re.sub(r"\s+", " ", value).strip()
        return value


class DocumentData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    document_type: DocumentType
    supplier: str | None = None
    number: str | None = None
    date: str | None = None
    currency: str | None = None
    items: list[LineItem] = Field(default_factory=list)
    tax: Decimal | None = None
    discount: Decimal | None = None
    total: Decimal | None = None
    missing_fields: list[str] = Field(default_factory=list)
    extraction_method: str = "rules"
    text_source: str | None = None
    warnings: list[str] = Field(default_factory=list)

    @field_validator("supplier", "number", "date", "currency", mode="before")
    @classmethod
    def _parse_text(cls, value: Any) -> Any:
        return clean_optional_text(value)

    @field_validator("tax", "discount", "total", mode="before")
    @classmethod
    def _parse_numbers(cls, value: Any) -> Any:
        return clean_decimal(value)


TOP_LEVEL_FIELDS = ("supplier", "number", "date", "tax", "discount", "total")
LINE_FIELDS = ("name", "quantity", "unit_price", "line_total")


def refresh_missing_fields(doc: DocumentData) -> DocumentData:
    """Recompute missing-value markers from the current field values."""
    missing: list[str] = []
    for field_name in TOP_LEVEL_FIELDS:
        value = getattr(doc, field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field_name)
    if not doc.items:
        missing.append("items")
    doc.missing_fields = missing

    for item in doc.items:
        item_missing: list[str] = []
        if not item.name.strip():
            item_missing.append("name")
        for field_name in ("quantity", "unit_price", "line_total"):
            if getattr(item, field_name) is None:
                item_missing.append(field_name)
        item.missing_fields = item_missing
    return doc


class LLMItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None

    @field_validator("quantity", "unit_price", "line_total", mode="before")
    @classmethod
    def _parse_numbers(cls, value: Any) -> Any:
        return clean_decimal(value)

    @field_validator("name", mode="before")
    @classmethod
    def _parse_name(cls, value: Any) -> Any:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Line item name is required")
        return re.sub(r"\s+", " ", value).strip()


class LLMResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    supplier: str | None = None
    number: str | None = None
    date: str | None = None
    currency: str | None = None
    items: list[LLMItem] = Field(default_factory=list)
    tax: Decimal | None = None
    discount: Decimal | None = None
    total: Decimal | None = None

    @field_validator("supplier", "number", "date", "currency", mode="before")
    @classmethod
    def _parse_text(cls, value: Any) -> Any:
        return clean_optional_text(value)

    @field_validator("tax", "discount", "total", mode="before")
    @classmethod
    def _parse_numbers(cls, value: Any) -> Any:
        return clean_decimal(value)


class FieldDiff(BaseModel):
    field: Literal["unit_price", "quantity", "line_total"]
    po_value: Decimal | None = None
    invoice_value: Decimal | None = None
    delta: Decimal | None = None
    line_impact: Decimal | None = None
    reason: str


class MatchRow(BaseModel):
    id: str
    status: RowStatus
    po_item: LineItem | None = None
    invoice_item: LineItem | None = None
    similarity: float | None = None
    differences: list[FieldDiff] = Field(default_factory=list)
    reason: str = ""


class Summary(BaseModel):
    items_matched: int = 0
    fuzzy_pending: int = 0
    price_differences: int = 0
    quantity_differences: int = 0
    line_total_differences: int = 0
    missing_items: int = 0
    extra_items: int = 0
    total_discrepancy: Decimal | None = None
    po_total: Decimal | None = None
    invoice_total: Decimal | None = None
    po_calculated_total: Decimal | None = None
    invoice_calculated_total: Decimal | None = None
    po_total_mismatch: bool = False
    invoice_total_mismatch: bool = False
    missing_values: int = 0
    status: Literal["Matched", "Review required"] = "Matched"
    issues: list[str] = Field(default_factory=list)


class ComparisonResult(BaseModel):
    rows: list[MatchRow] = Field(default_factory=list)
    summary: Summary = Field(default_factory=Summary)
    decisions: dict[str, DecisionValue] = Field(default_factory=dict)


class ComparisonResponse(BaseModel):
    comparison_id: str
    created_at: str
    updated_at: str
    po_filename: str | None = None
    invoice_filename: str | None = None
    po: DocumentData
    invoice: DocumentData
    result: ComparisonResult


class RerunRequest(BaseModel):
    comparison_id: str | None = None
    po: DocumentData
    invoice: DocumentData
    decisions: dict[str, DecisionValue] = Field(default_factory=dict)


class HistoryItem(BaseModel):
    comparison_id: str
    created_at: str
    updated_at: str
    po_filename: str | None = None
    invoice_filename: str | None = None
    supplier: str | None = None
    po_number: str | None = None
    invoice_number: str | None = None
    status: str = "Matched"
    total_discrepancy: Decimal | None = None
