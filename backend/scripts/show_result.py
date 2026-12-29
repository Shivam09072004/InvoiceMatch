"""Print a readable summary of a saved /api/compare JSON response."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    path = Path(sys.argv[1])
    data = json.loads(path.read_text(encoding="utf-8"))
    summary = data["result"]["summary"]
    print(f"comparison_id: {data['comparison_id']}")
    print(f"files: {data['po_filename']} -> {data['invoice_filename']}")
    print(f"status: {summary['status']}")
    print(
        "items_matched: {items_matched} | price_differences: {price_differences} | "
        "quantity_differences: {quantity_differences} | total_discrepancy: {total_discrepancy}".format(**summary)
    )
    print(
        f"missing_items: {summary['missing_items']} | extra_items: {summary['extra_items']} | "
        f"fuzzy_pending: {summary['fuzzy_pending']} | missing_values: {summary['missing_values']}"
    )
    print("issues:")
    for issue in summary["issues"]:
        print(f" - {issue}")
    print("rows:")
    for row in data["result"]["rows"]:
        po_name = row["po_item"]["name"] if row["po_item"] else "-"
        inv_name = row["invoice_item"]["name"] if row["invoice_item"] else "-"
        print(f" - {row['status']}: {po_name} -> {inv_name} | {row['reason']}")
    for side in ("po", "invoice"):
        doc = data[side]
        print(
            f"{side}: supplier={doc['supplier']!r} number={doc['number']!r} date={doc['date']!r} "
            f"total={doc['total']!r} method={doc['extraction_method']} source={doc['text_source']} "
            f"warnings={len(doc['warnings'])} missing={doc['missing_fields']}"
        )
        for warning in doc["warnings"]:
            print(f"   warning: {warning}")


if __name__ == "__main__":
    main()
