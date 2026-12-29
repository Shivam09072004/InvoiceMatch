"""Rule-based extraction of invoice / purchase order fields from plain text.

The document text is handled as untrusted data: it is only matched against
fixed patterns and is never executed or treated as instructions.
"""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from .config import llm_configured
from .schemas import DocumentData, LineItem, clean_decimal, refresh_missing_fields

NUM_PATTERN = r"[-+]?\d[\d,]*(?:\.\d+)?"
NUM_CELL_RE = re.compile(
    r"^[-+]?\(?\s*(?:₹|rs\.?|inr|usd|\$)?\s*(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?\s*\)?$",
    re.IGNORECASE,
)
AMOUNT_RE = re.compile(
    r"[-+]?\(?\s*(?:₹|rs\.?|inr|usd|eur|gbp|\$|€|£)?\s*(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?\s*\)?",
    re.IGNORECASE,
)

DATE_PATTERNS = [
    (r"^\s*(?:invoice\s+date|po\s+date|p\.?o\.?\s+date|order\s+date|issue\s+date|issued\s+on|dated|date)\s*[:\-]\s*(\d{4}-\d{1,2}-\d{1,2})\s*$", "ymd"),
    (r"^\s*(?:invoice\s+date|po\s+date|p\.?o\.?\s+date|order\s+date|issue\s+date|issued\s+on|dated|date)\s*[:\-]\s*(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4})\s*$", "dmy"),
    (r"^\s*(?:invoice\s+date|po\s+date|p\.?o\.?\s+date|order\s+date|issue\s+date|issued\s+on|dated|date)\s*[:\-]\s*([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{1,4}|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{1,4})\s*$", "text"),
]

SUPPLIER_PATTERNS = [
    r"^\s*(?:supplier|vendor|seller|bill(?:ed)?\s+from|issued\s+by|sold\s+by|company\s+name|from)\s*[:\-]\s*(.+?)\s*$",
]

PO_NUMBER_PATTERNS = [
    r"\bpurchase\s+order\s*(?:number|no\.?|num\.?|#|id)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/_]*)",
    r"\bp\.?\s*o\.?\s*(?:number|no\.?|num\.?|#)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/_]*)",
    r"^\s*(?:order\s+)?(?:number|no\.?|ref(?:erence)?|#)\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9\-/_]*)",
]

INVOICE_NUMBER_PATTERNS = [
    r"\binvoice\s*(?:number|no\.?|num\.?|#|id)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/_]*)",
    r"\b(?:bill|tax\s+invoice)\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/_]*)",
    r"^\s*(?:number|no\.?|ref(?:erence)?|#)\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9\-/_]*)",
]

TAX_PATTERNS = [
    r"^\s*(?:tax|gst|vat|sales\s+tax|tax\s+amount|gst\s+amount|vat\s+amount)\s*(?:\(?\s*\d+(?:\.\d+)?\s*%\s*\)?)?\s*[:\-]\s*(.+)$",
]
DISCOUNT_PATTERNS = [
    r"^\s*(?:discount|disc\.?|trade\s+discount|less\s+discount|rebate)\s*(?:\(?\s*\d+(?:\.\d+)?\s*%\s*\)?)?\s*[:\-]\s*(.+)$",
]
TOTAL_PATTERNS = [
    r"^\s*(?:grand\s+total|total\s+amount|total\s+due|amount\s+due|invoice\s+total|net\s+amount|net\s+payable|total\s+payable|balance\s+due|amount\s+payable)\s*(?:\([^)]*\))?\s*[:\-]\s*(.+)$",
    r"^\s*total\s*(?:\([^)]*\))?\s*[:\-]\s*(.+)$",
    r"^\s*total\s+((?:₹|rs\.?|inr|\$)?\s*[\d,]+(?:\.\d+)?)\s*$",
]

SUMMARY_RE = re.compile(
    r"^\s*(?:sub\s*-?\s*total|subtotal|tax|gst|vat|sales\s+tax|tax\s+amount|discount|disc\.?|"
    r"less\s+discount|grand\s+total|total\s+amount|total\s+due|amount\s+due|invoice\s+total|"
    r"net\s+amount|net\s+payable|total\s+payable|balance\s+due|total|amount\s+in\s+words|notes?|terms|"
    r"thank|payment|bank\s+details|declaration)\b(?:\s*\([^)]*\))?(?:\s*\d+(?:\.\d+)?\s*%)?\s*[:\-]?\s*(?:$|[\d₹$€£(])",
    re.IGNORECASE,
)

META_RE = re.compile(
    r"^\s*(?:supplier|vendor|seller|bill(?:ed)?\s+(?:from|to)|ship\s+to|sold\s+by|issued\s+by|"
    r"invoice|purchase\s+order|p\.?\s*o\.?\s*(?:number|no\.?|#)|date|dated|currency|gstin|pan|"
    r"phone|tel|email|e-mail|address|state|place\s+of\s+supply|contact|gst|vat|tax\s+invoice)\b",
    re.IGNORECASE,
)

FOOTER_RE = re.compile(
    r"^\s*(?:page\s+\d+(?:\s*(?:of|/)\s*\d+)?|-\s*\d+\s*-|continued\b|this\s+is\s+a\s+computer|"
    r"authorized\s+signatory|signature|for\s+.+)$",
    re.IGNORECASE,
)


def _clean_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.replace("\t", "  ").replace("\u00a0", " ").rstrip()
        lines.append(line)
    return lines


def parse_date(value: str | None) -> str | None:
    """Return an ISO date (YYYY-MM-DD) or None. Ambiguous numeric dates are day-first."""
    if not value:
        return None
    text = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", value.strip(), flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).replace(".", " ") if re.search(r"[A-Za-z]", text) else text
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%Y/%m/%d",
        "%d/%m/%y",
        "%d-%m-%y",
        "%d %b %Y",
        "%d %B %Y",
        "%d %b, %Y",
        "%d %B, %Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%b %d %Y",
        "%B %d %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_amount(value: str | None) -> Decimal | None:
    if not value:
        return None
    match = AMOUNT_RE.search(value)
    if not match:
        return None
    try:
        return clean_decimal(match.group(0))
    except ValueError:
        return None


def _find_first(lines: list[str], patterns: list[str], flags: int = re.IGNORECASE) -> str | None:
    for pattern in patterns:
        compiled = re.compile(pattern, flags)
        for line in lines:
            match = compiled.search(line)
            if match:
                value = match.group(1).strip().rstrip(",;")
                if value:
                    return value
    return None


def _find_date(lines: list[str]) -> str | None:
    for pattern, _kind in DATE_PATTERNS:
        compiled = re.compile(pattern, re.IGNORECASE)
        for line in lines:
            match = compiled.search(line)
            if match:
                parsed = parse_date(match.group(1))
                if parsed:
                    return parsed
    return None


def _find_currency(lines: list[str], text: str) -> str | None:
    labeled = re.search(r"^\s*currency\s*[:\-]\s*([A-Za-z]{3})\b", text, re.IGNORECASE | re.MULTILINE)
    if labeled:
        return labeled.group(1).upper()
    code = re.search(r"\b(INR|USD|EUR|GBP|AUD|CAD|SGD|AED|JPY)\b", text)
    if code:
        return code.group(1)
    if "₹" in text or re.search(r"\bRs\.?\s*\d", text, re.IGNORECASE):
        return "INR"
    if "$" in text:
        return "USD"
    if "€" in text:
        return "EUR"
    if "£" in text:
        return "GBP"
    return None


def _is_table_header(line: str) -> bool:
    low = line.lower()
    has_item = bool(re.search(r"\b(item|items|description|product|particulars|line\s+item)\b", low))
    has_qty = bool(re.search(r"\b(qty|quantity|units)\b", low))
    has_price = bool(re.search(r"\b(unit\s+price|unit\s+cost|price|rate)\b", low))
    has_total = bool(re.search(r"\b(line\s+total|amount|total)\b", low))
    return has_item and has_qty and has_price and has_total


def _is_number_cell(value: str) -> bool:
    return bool(NUM_CELL_RE.fullmatch(value.strip()))


def _split_columns(line: str) -> list[str]:
    if "|" in line:
        parts = line.split("|")
    elif "\t" in line:
        parts = line.split("\t")
    else:
        parts = re.split(r"\s{2,}", line)
    return [part.strip() for part in parts if part.strip()]


def _parse_row(line: str) -> LineItem | None:
    if not re.search(r"[A-Za-z]", line):
        return None

    parts = _split_columns(line)
    numbers: list[str] = []
    name = ""
    if len(parts) >= 2:
        index = len(parts) - 1
        collected: list[str] = []
        while index >= 1 and _is_number_cell(parts[index]):
            collected.insert(0, parts[index])
            index -= 1
        if collected:
            numbers = collected
            name = " ".join(parts[: index + 1])

    if not numbers:
        three = re.match(
            rf"^(.*?[A-Za-z].*?)\s+({NUM_PATTERN})\s+({NUM_PATTERN})\s+({NUM_PATTERN})\s*$",
            line,
        )
        if three:
            name = three.group(1)
            numbers = [three.group(2), three.group(3), three.group(4)]
        else:
            two = re.match(rf"^(.*?[A-Za-z].*?)\s+({NUM_PATTERN})\s+({NUM_PATTERN})\s*$", line)
            if two:
                name = two.group(1)
                numbers = [two.group(2), two.group(3)]
            else:
                return None

    name = name.strip(" :-|")
    if not name:
        return None

    try:
        if len(numbers) >= 3:
            quantity, unit_price, line_total = clean_decimal(numbers[-3]), clean_decimal(numbers[-2]), clean_decimal(numbers[-1])
        elif len(numbers) == 2:
            quantity, unit_price, line_total = clean_decimal(numbers[0]), clean_decimal(numbers[1]), None
        else:
            quantity, unit_price, line_total = clean_decimal(numbers[0]), None, None
    except ValueError:
        return None

    return LineItem(name=name, quantity=quantity, unit_price=unit_price, line_total=line_total)


def _parse_items(lines: list[str]) -> list[LineItem]:
    header_index: int | None = None
    for index, line in enumerate(lines):
        if _is_table_header(line):
            header_index = index
            break

    if header_index is not None:
        items: list[LineItem] = []
        for line in lines[header_index + 1 :]:
            stripped = line.strip()
            if not stripped:
                continue
            if _is_table_header(stripped) or FOOTER_RE.match(stripped):
                continue
            if SUMMARY_RE.match(stripped):
                break
            row = _parse_row(stripped)
            if row:
                items.append(row)
            elif items and not re.search(r"\d", stripped) and not META_RE.match(stripped):
                # A wrapped item name on the next line.
                items[-1].name = f"{items[-1].name} {stripped.strip()}".strip()
        if items:
            return items

    # Fallback: rows with 2 or 3 trailing numbers, skipping labels and headers.
    fallback_items: list[LineItem] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or _is_table_header(stripped):
            continue
        if SUMMARY_RE.match(stripped) or META_RE.match(stripped) or FOOTER_RE.match(stripped):
            continue
        row = _parse_row(stripped)
        if row:
            fallback_items.append(row)
    return fallback_items


def parse_document_rules(
    text: str,
    doc_type: str,
    text_source: str | None = None,
    warnings: list[str] | None = None,
    extraction_method: str = "rules",
) -> DocumentData:
    lines = _clean_lines(text)
    number_patterns = PO_NUMBER_PATTERNS if doc_type == "purchase_order" else INVOICE_NUMBER_PATTERNS

    supplier = _find_first(lines, SUPPLIER_PATTERNS)
    number = _find_first(lines, number_patterns)
    date_value = _find_date(lines)
    tax = parse_amount(_find_first(lines, TAX_PATTERNS))
    discount = parse_amount(_find_first(lines, DISCOUNT_PATTERNS))
    total = parse_amount(_find_first(lines, TOTAL_PATTERNS))
    currency = _find_currency(lines, text)
    items = _parse_items(lines)

    doc = DocumentData(
        document_type=doc_type,  # type: ignore[arg-type]
        supplier=supplier,
        number=number,
        date=date_value,
        currency=currency,
        items=items,
        tax=tax,
        discount=discount,
        total=total,
        extraction_method=extraction_method,
        text_source=text_source,
        warnings=list(warnings or []),
    )
    return refresh_missing_fields(doc)


def extract_document(
    text: str,
    doc_type: str,
    text_source: str | None = None,
    warnings: list[str] | None = None,
) -> DocumentData:
    """Use the LLM when configured; otherwise (or on failure) use the rule parser."""
    base_warnings = list(warnings or [])
    if llm_configured():
        try:
            from .llm import extract_with_llm

            doc = extract_with_llm(text, doc_type, text_source, base_warnings)
            return refresh_missing_fields(doc)
        except Exception as exc:  # noqa: BLE001 - fall back for any LLM problem
            message = str(exc).replace("\n", " ")[:180]
            base_warnings.append(
                f"LLM extraction was not usable ({type(exc).__name__}: {message}). "
                "The rule-based parser was used instead."
            )
    return parse_document_rules(text, doc_type, text_source, base_warnings)
