"""SQLite storage for comparison history."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from .config import database_path
from .schemas import ComparisonResponse, ComparisonResult, DocumentData, HistoryItem

SCHEMA = """
CREATE TABLE IF NOT EXISTS comparisons (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    po_filename TEXT,
    invoice_filename TEXT,
    supplier TEXT,
    po_number TEXT,
    invoice_number TEXT,
    status TEXT NOT NULL,
    total_discrepancy TEXT,
    po_json TEXT NOT NULL,
    invoice_json TEXT NOT NULL,
    decisions_json TEXT NOT NULL,
    result_json TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with _connect() as connection:
        connection.execute(SCHEMA)


def _values(response: ComparisonResponse) -> tuple:
    summary = response.result.summary
    return (
        response.comparison_id,
        response.created_at,
        response.updated_at,
        response.po_filename,
        response.invoice_filename,
        response.po.supplier,
        response.po.number,
        response.invoice.number,
        summary.status,
        str(summary.total_discrepancy) if summary.total_discrepancy is not None else None,
        response.po.model_dump_json(),
        response.invoice.model_dump_json(),
        json.dumps(response.result.decisions),
        response.result.model_dump_json(),
    )


def save_comparison(response: ComparisonResponse) -> None:
    with _connect() as connection:
        connection.execute(SCHEMA)
        connection.execute(
            """
            INSERT OR REPLACE INTO comparisons (
                id, created_at, updated_at, po_filename, invoice_filename, supplier,
                po_number, invoice_number, status, total_discrepancy,
                po_json, invoice_json, decisions_json, result_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            _values(response),
        )


def update_comparison(response: ComparisonResponse) -> None:
    with _connect() as connection:
        connection.execute(SCHEMA)
        connection.execute(
            """
            UPDATE comparisons SET
                updated_at = ?, po_filename = ?, invoice_filename = ?, supplier = ?,
                po_number = ?, invoice_number = ?, status = ?, total_discrepancy = ?,
                po_json = ?, invoice_json = ?, decisions_json = ?, result_json = ?
            WHERE id = ?
            """,
            (
                response.updated_at,
                response.po_filename,
                response.invoice_filename,
                response.po.supplier,
                response.po.number,
                response.invoice.number,
                response.result.summary.status,
                str(response.result.summary.total_discrepancy)
                if response.result.summary.total_discrepancy is not None
                else None,
                response.po.model_dump_json(),
                response.invoice.model_dump_json(),
                json.dumps(response.result.decisions),
                response.result.model_dump_json(),
                response.comparison_id,
            ),
        )


def get_comparison(comparison_id: str) -> ComparisonResponse | None:
    with _connect() as connection:
        connection.execute(SCHEMA)
        row = connection.execute("SELECT * FROM comparisons WHERE id = ?", (comparison_id,)).fetchone()
    if row is None:
        return None
    return ComparisonResponse(
        comparison_id=row["id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        po_filename=row["po_filename"],
        invoice_filename=row["invoice_filename"],
        po=DocumentData.model_validate_json(row["po_json"]),
        invoice=DocumentData.model_validate_json(row["invoice_json"]),
        result=ComparisonResult.model_validate_json(row["result_json"]),
    )


def list_history() -> list[HistoryItem]:
    with _connect() as connection:
        connection.execute(SCHEMA)
        rows = connection.execute(
            """
            SELECT id, created_at, updated_at, po_filename, invoice_filename, supplier,
                   po_number, invoice_number, status, total_discrepancy
            FROM comparisons
            ORDER BY updated_at DESC, created_at DESC
            """
        ).fetchall()
    return [
        HistoryItem(
            comparison_id=row["id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            po_filename=row["po_filename"],
            invoice_filename=row["invoice_filename"],
            supplier=row["supplier"],
            po_number=row["po_number"],
            invoice_number=row["invoice_number"],
            status=row["status"],
            total_discrepancy=row["total_discrepancy"],
        )
        for row in rows
    ]


def delete_comparison(comparison_id: str) -> bool:
    with _connect() as connection:
        connection.execute(SCHEMA)
        cursor = connection.execute("DELETE FROM comparisons WHERE id = ?", (comparison_id,))
        return cursor.rowcount > 0
