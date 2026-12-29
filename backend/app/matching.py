"""Compare purchase order and invoice data with exact Decimal arithmetic."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher

from .schemas import (
    ComparisonResult,
    DecisionValue,
    DocumentData,
    FieldDiff,
    LineItem,
    MatchRow,
    Summary,
    refresh_missing_fields,
)

FUZZY_THRESHOLD = 0.78
TWO_PLACES = Decimal("0.01")
TOTAL_TOLERANCE = Decimal("0.01")

SIZE_ALIASES = {
    "xs": "xs",
    "s": "s",
    "small": "s",
    "m": "m",
    "medium": "m",
    "l": "l",
    "large": "l",
    "xl": "xl",
    "xxl": "xxl",
    "2xl": "xxl",
    "xxxl": "xxxl",
    "3xl": "xxxl",
}

COLOR_WORDS = {
    "black", "white", "blue", "red", "green", "grey", "gray", "silver", "gold",
    "pink", "yellow", "purple", "orange", "brown", "navy", "beige", "maroon",
}


def pair_key(po_item_id: str, invoice_item_id: str) -> str:
    return f"{po_item_id}::{invoice_item_id}"


def fmt_qty(value: Decimal | None) -> str:
    if value is None:
        return "—"
    normalized = value.normalize()
    if normalized == 0:
        return "0"
    return format(normalized, "f")


def fmt_money(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return format(value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP), "f")


def signed_money(value: Decimal) -> str:
    prefix = "+" if value > 0 else ""
    return f"{prefix}{fmt_money(value)}"


def normalize_name(name: str) -> str:
    text = name.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _singular(token: str) -> str:
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def name_similarity(a: str, b: str) -> float:
    na, nb = normalize_name(a), normalize_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    sequence_score = SequenceMatcher(None, na, nb).ratio()
    tokens_a = [_singular(token) for token in na.split()]
    tokens_b = [_singular(token) for token in nb.split()]
    used: set[int] = set()
    matched = 0
    for token_a in tokens_a:
        for index, token_b in enumerate(tokens_b):
            if index in used:
                continue
            if (
                token_a == token_b
                or (min(len(token_a), len(token_b)) >= 3 and (token_a.startswith(token_b) or token_b.startswith(token_a)))
                or SequenceMatcher(None, token_a, token_b).ratio() >= 0.88
            ):
                matched += 1
                used.add(index)
                break
    token_score = matched / max(len(tokens_a), len(tokens_b))
    return round(max(sequence_score, token_score), 4)


def extract_variants(name: str) -> dict[str, str]:
    """Extract variant attributes (capacity, size, color) that must not be changed by a match."""
    variants: dict[str, str] = {}
    lower = name.lower()

    capacity = re.search(r"(\d+(?:\.\d+)?)\s*(tb|gb|mb)\b", lower)
    if capacity:
        amount = Decimal(capacity.group(1))
        unit = capacity.group(2)
        if unit == "tb":
            gb = amount * Decimal(1024)
        elif unit == "mb":
            gb = amount / Decimal(1024)
        else:
            gb = amount
        variants["capacity"] = f"{gb.normalize():f}gb"

    size = re.search(r"\bsize\s*[:\-]?\s*(xxxl|xxl|xl|xs|s|m|l|\d+(?:\.\d+)?)(?![a-z0-9])", lower)
    if size:
        raw_size = size.group(1)
        variants["size"] = SIZE_ALIASES.get(raw_size, raw_size)
    else:
        upper_tokens = re.findall(r"(?<![\w-])(XXXL|XXL|XL|XS|S|M|L)(?![\w-])", name)
        if upper_tokens:
            variants["size"] = SIZE_ALIASES[upper_tokens[0].lower()]

    tokens = set(re.findall(r"[a-z]+", lower))
    colors = sorted(tokens & COLOR_WORDS)
    if colors:
        variants["color"] = ",".join(colors)

    return variants


def variant_conflict_detail(a: str, b: str) -> str | None:
    """Return a description of the variant difference, or None if compatible."""
    variants_a = extract_variants(a)
    variants_b = extract_variants(b)
    differences: list[str] = []
    for key in sorted(set(variants_a) | set(variants_b)):
        value_a = variants_a.get(key)
        value_b = variants_b.get(key)
        if value_a != value_b:
            differences.append(f"{key}: {value_a or 'not stated'} vs {value_b or 'not stated'}")
    return "; ".join(differences) if differences else None


def variant_conflict(a: str, b: str) -> bool:
    return variant_conflict_detail(a, b) is not None


def _calculated_total(doc: DocumentData) -> Decimal | None:
    if not doc.items:
        return None
    total = Decimal("0")
    for item in doc.items:
        if item.line_total is not None:
            total += item.line_total
        elif item.quantity is not None and item.unit_price is not None:
            total += item.quantity * item.unit_price
        else:
            return None
    return total


def _line_differences(po_item: LineItem, invoice_item: LineItem) -> list[FieldDiff]:
    differences: list[FieldDiff] = []
    po, inv = po_item, invoice_item

    if po.quantity is not None and inv.quantity is not None and po.quantity != inv.quantity:
        delta = inv.quantity - po.quantity
        price = po.unit_price if po.unit_price is not None else inv.unit_price
        impact = delta * price if price is not None else None
        reason = (
            f"Quantity differs: PO {fmt_qty(po.quantity)}, invoice {fmt_qty(inv.quantity)} "
            f"(difference {fmt_qty(delta)})."
        )
        if impact is not None:
            reason += f" Line impact {signed_money(impact)}."
        differences.append(
            FieldDiff(
                field="quantity",
                po_value=po.quantity,
                invoice_value=inv.quantity,
                delta=delta,
                line_impact=impact,
                reason=reason,
            )
        )

    unit_price_different = (
        po.unit_price is not None and inv.unit_price is not None and po.unit_price != inv.unit_price
    )
    if unit_price_different:
        delta = inv.unit_price - po.unit_price  # type: ignore[operator]
        quantity = inv.quantity if inv.quantity is not None else po.quantity
        impact = delta * quantity if quantity is not None else None
        reason = (
            f"Unit price differs: PO {fmt_money(po.unit_price)}, invoice {fmt_money(inv.unit_price)} "
            f"({signed_money(delta)} each)"
        )
        reason += f"; line impact {signed_money(impact)}." if impact is not None else "."
        differences.append(
            FieldDiff(
                field="unit_price",
                po_value=po.unit_price,
                invoice_value=inv.unit_price,
                delta=delta,
                line_impact=impact,
                reason=reason,
            )
        )

    if po.line_total is not None and inv.line_total is not None and po.line_total != inv.line_total:
        delta = inv.line_total - po.line_total
        quantity_compared = po.quantity is not None and inv.quantity is not None
        price_compared = po.unit_price is not None and inv.unit_price is not None
        quantity_different = quantity_compared and po.quantity != inv.quantity
        price_different = price_compared and po.unit_price != inv.unit_price
        # A line total difference caused by a quantity or price difference is already implied.
        # Only flag the line total on its own when quantity and price agree (or cannot be compared).
        if not quantity_different and not price_different:
            if quantity_compared and price_compared:
                note = ", although quantity and unit price are equal"
            else:
                note = ""
            differences.append(
                FieldDiff(
                    field="line_total",
                    po_value=po.line_total,
                    invoice_value=inv.line_total,
                    delta=delta,
                    line_impact=delta,
                    reason=(
                        f"Line total differs: PO {fmt_money(po.line_total)}, invoice "
                        f"{fmt_money(inv.line_total)} ({signed_money(delta)}){note}."
                    ),
                )
            )
    return differences


def _pct(similarity: float) -> str:
    return f"{round(similarity * 100)}%"


def _missing_value_issues(doc: DocumentData, label: str) -> tuple[int, str | None]:
    entries: list[str] = []
    count = len(doc.missing_fields)
    if doc.missing_fields:
        entries.append(", ".join(doc.missing_fields))
    for item in doc.items:
        if item.missing_fields:
            count += len(item.missing_fields)
            entries.append(f"line '{item.name or '(unnamed)'}': {', '.join(item.missing_fields)}")
    if not entries:
        return 0, None
    return count, f"Missing values on the {label} (not guessed): " + "; ".join(entries) + "."


def _variant_note(item: LineItem, candidates: list[LineItem], opposite_label: str) -> str | None:
    best: tuple[float, str, str] | None = None
    for candidate in candidates:
        detail = variant_conflict_detail(item.name, candidate.name)
        if not detail:
            continue
        similarity = name_similarity(item.name, candidate.name)
        if similarity >= 0.5 and (best is None or similarity > best[0]):
            best = (similarity, candidate.name, detail)
    if best is None:
        return None
    return (
        f"Not matched to {opposite_label} item '{best[1]}': different variant ({best[2]})."
    )


def _rejected_note(item: LineItem, candidates: list[LineItem], rejected_keys: set[str], item_is_po: bool) -> str | None:
    for candidate in candidates:
        key = pair_key(item.id, candidate.id) if item_is_po else pair_key(candidate.id, item.id)
        if key in rejected_keys:
            return f"Fuzzy match with '{candidate.name}' was rejected."
    return None


def compare_documents(
    po_doc: DocumentData,
    invoice_doc: DocumentData,
    decisions: dict[str, DecisionValue] | None = None,
) -> ComparisonResult:
    decisions = dict(decisions or {})
    po = refresh_missing_fields(po_doc.model_copy(deep=True))
    invoice = refresh_missing_fields(invoice_doc.model_copy(deep=True))

    po_items = list(po.items)
    invoice_items = list(invoice.items)
    used_po: set[str] = set()
    used_inv: set[str] = set()
    # (sort_group, po_index, inv_index, row)
    ordered_rows: list[tuple[int, int, int, MatchRow]] = []
    po_index = {item.id: index for index, item in enumerate(po_items)}
    inv_index = {item.id: index for index, item in enumerate(invoice_items)}

    # 1. Exact name matches (never across different variants).
    for p_item in po_items:
        if not p_item.name.strip():
            continue
        target = normalize_name(p_item.name)
        for i_item in invoice_items:
            if i_item.id in used_inv or not i_item.name.strip():
                continue
            if normalize_name(i_item.name) != target:
                continue
            if variant_conflict(p_item.name, i_item.name):
                continue
            used_po.add(p_item.id)
            used_inv.add(i_item.id)
            differences = _line_differences(p_item, i_item)
            reason = "Exact name match."
            if differences:
                reason += " " + " ".join(diff.reason for diff in differences)
            ordered_rows.append(
                (
                    0,
                    po_index[p_item.id],
                    inv_index[i_item.id],
                    MatchRow(
                        id=f"pair-{p_item.id}-{i_item.id}",
                        status="matched",
                        po_item=p_item,
                        invoice_item=i_item,
                        differences=differences,
                        reason=reason,
                    ),
                )
            )
            break

    # 2. Fuzzy candidates among the remaining items.
    remaining_po = [item for item in po_items if item.id not in used_po and item.name.strip()]
    remaining_inv = [item for item in invoice_items if item.id not in used_inv and item.name.strip()]
    candidates: list[tuple[float, int, int, LineItem, LineItem]] = []
    for p_item in remaining_po:
        for i_item in remaining_inv:
            if variant_conflict(p_item.name, i_item.name):
                continue
            similarity = name_similarity(p_item.name, i_item.name)
            if similarity >= FUZZY_THRESHOLD:
                candidates.append((similarity, po_index[p_item.id], inv_index[i_item.id], p_item, i_item))
    candidates.sort(key=lambda candidate: (-candidate[0], candidate[1], candidate[2]))

    rejected_keys = {key for key, value in decisions.items() if value == "reject"}

    for similarity, _, _, p_item, i_item in candidates:
        if p_item.id in used_po or i_item.id in used_inv:
            continue
        key = pair_key(p_item.id, i_item.id)
        if key in rejected_keys:
            continue
        used_po.add(p_item.id)
        used_inv.add(i_item.id)
        differences = _line_differences(p_item, i_item)
        diff_text = " ".join(diff.reason for diff in differences)
        if decisions.get(key) == "confirm":
            status = "fuzzy_confirmed"
            reason = f"Fuzzy match confirmed ({_pct(similarity)} similar)."
            if diff_text:
                reason += " " + diff_text
        else:
            status = "fuzzy_pending"
            reason = (
                f"Possible fuzzy match ({_pct(similarity)} similar). Confirm or reject it before "
                "it counts as matched."
            )
            if diff_text:
                reason += " If confirmed: " + diff_text
        ordered_rows.append(
            (
                0,
                po_index[p_item.id],
                inv_index[i_item.id],
                MatchRow(
                    id=f"pair-{p_item.id}-{i_item.id}",
                    status=status,  # type: ignore[arg-type]
                    po_item=p_item,
                    invoice_item=i_item,
                    similarity=similarity,
                    differences=differences,
                    reason=reason,
                ),
            )
        )

    unmatched_po = [item for item in po_items if item.id not in used_po]
    unmatched_inv = [item for item in invoice_items if item.id not in used_inv]

    # 3. Missing items (on PO, not on invoice).
    for p_item in unmatched_po:
        if not p_item.name.strip():
            reason = "This purchase order line has no item name, so it cannot be matched."
        else:
            reason = "On the purchase order but missing from the invoice."
            variant_note = _variant_note(p_item, unmatched_inv, "invoice")
            if variant_note:
                reason += " " + variant_note
            else:
                rejected_note = _rejected_note(p_item, unmatched_inv, rejected_keys, item_is_po=True)
                if rejected_note:
                    reason += " " + rejected_note
        ordered_rows.append(
            (
                1,
                po_index[p_item.id],
                -1,
                MatchRow(
                    id=f"missing-{p_item.id}",
                    status="missing_in_invoice",
                    po_item=p_item,
                    reason=reason,
                ),
            )
        )

    # 4. Extra items (on invoice, not on PO).
    for i_item in unmatched_inv:
        if not i_item.name.strip():
            reason = "This invoice line has no item name, so it cannot be matched."
        else:
            reason = "On the invoice but not on the purchase order."
            variant_note = _variant_note(i_item, unmatched_po, "purchase order")
            if variant_note:
                reason += " " + variant_note
            else:
                rejected_note = _rejected_note(i_item, unmatched_po, rejected_keys, item_is_po=False)
                if rejected_note:
                    reason += " " + rejected_note
        ordered_rows.append(
            (
                2,
                999999,
                inv_index[i_item.id],
                MatchRow(
                    id=f"extra-{i_item.id}",
                    status="extra_in_invoice",
                    invoice_item=i_item,
                    reason=reason,
                ),
            )
        )

    ordered_rows.sort(key=lambda entry: (entry[0], entry[1], entry[2]))
    rows = [entry[3] for entry in ordered_rows]

    # 5. Summary and issues.
    summary = Summary()
    issues: list[str] = []

    missing_count, po_missing_issue = _missing_value_issues(po, "purchase order")
    inv_missing_count, inv_missing_issue = _missing_value_issues(invoice, "invoice")
    summary.missing_values = missing_count + inv_missing_count
    if po_missing_issue:
        issues.append(po_missing_issue)
    if inv_missing_issue:
        issues.append(inv_missing_issue)

    for row in rows:
        if row.status in ("matched", "fuzzy_confirmed"):
            summary.items_matched += 1
            display = (row.po_item.name if row.po_item else "") or (row.invoice_item.name if row.invoice_item else "")
            if row.differences:
                fields = {diff.field for diff in row.differences}
                if "unit_price" in fields or "line_total" in fields:
                    summary.price_differences += 1
                if "quantity" in fields:
                    summary.quantity_differences += 1
                if "line_total" in fields:
                    summary.line_total_differences += 1
                for diff in row.differences:
                    issues.append(f"'{display}': {diff.reason}")
        elif row.status == "fuzzy_pending":
            summary.fuzzy_pending += 1
            p_name = row.po_item.name if row.po_item else ""
            i_name = row.invoice_item.name if row.invoice_item else ""
            issue = (
                f"Fuzzy match needs a decision: PO '{p_name}' vs invoice '{i_name}' "
                f"({_pct(row.similarity or 0)} similar). Confirm or reject it."
            )
            if row.differences:
                issue += " If confirmed: " + " ".join(diff.reason for diff in row.differences)
            issues.append(issue)
        elif row.status == "missing_in_invoice":
            summary.missing_items += 1
            display = row.po_item.name if row.po_item and row.po_item.name else "(unnamed PO line)"
            issues.append(f"Missing item on invoice: '{display}'. {row.reason}")
        elif row.status == "extra_in_invoice":
            summary.extra_items += 1
            display = row.invoice_item.name if row.invoice_item and row.invoice_item.name else "(unnamed invoice line)"
            issues.append(f"Extra item on invoice: '{display}'. {row.reason}")

    summary.po_total = po.total
    summary.invoice_total = invoice.total
    summary.po_calculated_total = _calculated_total(po)
    summary.invoice_calculated_total = _calculated_total(invoice)

    for label, doc, calculated in (
        ("purchase order", po, summary.po_calculated_total),
        ("invoice", invoice, summary.invoice_calculated_total),
    ):
        if doc.total is None:
            issues.append(f"The {label} total is missing; it was not guessed.")
            continue
        if calculated is None:
            issues.append(f"Cannot verify the {label} total: some line values are missing.")
            continue
        if doc.tax is None or doc.discount is None:
            issues.append(f"Cannot verify the {label} total: tax or discount is missing.")
            continue
        expected = calculated + doc.tax - doc.discount
        difference = doc.total - expected
        if abs(difference) > TOTAL_TOLERANCE:
            if label == "invoice":
                summary.invoice_total_mismatch = True
            else:
                summary.po_total_mismatch = True
            issues.append(
                f"The {label} total is wrong: stated total is {fmt_money(doc.total)}, but lines + tax "
                f"- discount = {fmt_money(expected)} (off by {signed_money(difference)})."
            )

    if po.total is not None and invoice.total is not None:
        summary.total_discrepancy = invoice.total - po.total
        if summary.total_discrepancy != 0:
            direction = "higher" if summary.total_discrepancy > 0 else "lower"
            issues.append(
                f"Total discrepancy: invoice total {fmt_money(invoice.total)} is "
                f"{fmt_money(abs(summary.total_discrepancy))} {direction} than the purchase order total "
                f"{fmt_money(po.total)}."
            )
    else:
        missing_side = "invoice" if invoice.total is None else "purchase order"
        issues.append(f"Total discrepancy cannot be calculated because the {missing_side} total is missing.")

    summary.issues = issues
    summary.status = "Review required" if issues else "Matched"

    return ComparisonResult(rows=rows, summary=summary, decisions=decisions)
