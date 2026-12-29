"use client";

import { useMemo, useState } from "react";
import { differenceLabel, formatAmount, formatQty } from "./format";
import { AlertIcon, CheckCircleIcon, EqualIcon, NotEqualIcon } from "./icons";
import type { DecisionValue, FieldDiff, LineItem, MatchRow, RowStatus } from "./types";

interface MatchTableProps {
  rows: MatchRow[];
  currency: string | null;
  busy: boolean;
  onDecision: (key: string, decision: DecisionValue) => void;
}

const STATUS_META: Record<
  RowStatus,
  { label: string; className: string; icon: "check" | "alert" }
> = {
  matched: {
    label: "Matched",
    className: "border-emerald-200 bg-emerald-50 text-emerald-800",
    icon: "check",
  },
  fuzzy_pending: {
    label: "Needs decision",
    className: "border-amber-200 bg-amber-50 text-amber-900",
    icon: "alert",
  },
  fuzzy_confirmed: {
    label: "Fuzzy match confirmed",
    className: "border-indigo-200 bg-indigo-50 text-indigo-800",
    icon: "check",
  },
  missing_in_invoice: {
    label: "Missing on invoice",
    className: "border-red-200 bg-red-50 text-red-800",
    icon: "alert",
  },
  extra_in_invoice: {
    label: "Extra on invoice",
    className: "border-orange-200 bg-orange-50 text-orange-800",
    icon: "alert",
  },
};

function isProblemRow(row: MatchRow): boolean {
  return row.status !== "matched" || row.differences.length > 0;
}

function rowPriority(row: MatchRow): number {
  if (row.status === "missing_in_invoice") return 0;
  if (row.status === "extra_in_invoice") return 1;
  if (row.status === "fuzzy_pending") return 2;
  if (row.differences.length > 0) return 3;
  if (row.status === "fuzzy_confirmed") return 4;
  return 5;
}

function keyFor(row: MatchRow): string | null {
  if (!row.po_item || !row.invoice_item) {
    return null;
  }
  return `${row.po_item.id}::${row.invoice_item.id}`;
}

function StatusBadge({
  status,
  similarity,
  hasDifferences,
}: {
  status: RowStatus;
  similarity: number | null;
  hasDifferences: boolean;
}) {
  const valueDiffers = status === "matched" && hasDifferences;
  const meta = valueDiffers
    ? { label: "Value differs", className: "border-amber-200 bg-amber-50 text-amber-900", icon: "alert" as const }
    : STATUS_META[status];
  const Icon = meta.icon === "check" ? CheckCircleIcon : AlertIcon;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span
        className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-semibold ${meta.className}`}
      >
        <Icon className="h-3.5 w-3.5 shrink-0" />
        {meta.label}
      </span>
      {similarity !== null && (
        <span className="text-xs text-slate-500">{Math.round(similarity * 100)}% name match</span>
      )}
    </div>
  );
}

function formatDiffValue(field: FieldDiff["field"], value: FieldDiff["po_value"], currency: string | null) {
  return field === "quantity" ? formatQty(value) : formatAmount(value, currency);
}

function ValuePiece({
  differs,
  children,
}: {
  differs: boolean;
  children: React.ReactNode;
}) {
  if (!differs) {
    return <span>{children}</span>;
  }
  return (
    <span className="inline-flex items-center gap-0.5 rounded-md bg-amber-100 px-1 py-0.5 font-semibold text-amber-950 ring-1 ring-amber-300">
      {children}
      <NotEqualIcon className="h-3 w-3 shrink-0" />
    </span>
  );
}

function LineAmount({
  item,
  diffs,
  currency,
}: {
  item: LineItem;
  diffs: Map<string, FieldDiff>;
  currency: string | null;
}) {
  if (!item) {
    return <span className="text-xs text-slate-400">Not on this document</span>;
  }
  return (
    <div className="flex flex-wrap items-center gap-x-1 gap-y-0.5 font-mono text-xs text-slate-700">
      <ValuePiece differs={diffs.has("quantity")}>{formatQty(item.quantity)}</ValuePiece>
      <span aria-hidden="true">×</span>
      <ValuePiece differs={diffs.has("unit_price")}>{formatAmount(item.unit_price, currency)}</ValuePiece>
      <span aria-hidden="true">=</span>
      <ValuePiece differs={diffs.has("line_total")}>{formatAmount(item.line_total, currency)}</ValuePiece>
    </div>
  );
}

function DifferenceList({
  differences,
  currency,
}: {
  differences: FieldDiff[];
  currency: string | null;
}) {
  if (differences.length === 0) {
    return null;
  }
  return (
    <ul className="mt-2 space-y-1.5">
      {differences.map((diff) => (
        <li key={diff.field} className="flex items-start gap-1.5 text-xs text-amber-950">
          <NotEqualIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" />
          <span className="min-w-0 break-words">
            <span className="font-semibold">{differenceLabel(diff.field)}:</span> ordered{" "}
            <span className="rounded bg-amber-100 px-1 font-semibold">
              {formatDiffValue(diff.field, diff.po_value, currency)}
            </span>{" "}
            but billed{" "}
            <span className="rounded bg-amber-100 px-1 font-semibold">
              {formatDiffValue(diff.field, diff.invoice_value, currency)}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function RowActions({
  row,
  busy,
  onDecision,
}: {
  row: MatchRow;
  busy: boolean;
  onDecision: (key: string, decision: DecisionValue) => void;
}) {
  const key = keyFor(row);
  if (!key) {
    return <span className="text-xs text-slate-400">No action needed</span>;
  }
  if (row.status === "matched" && row.differences.length > 0) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-900">
        <NotEqualIcon className="h-3.5 w-3.5" />
        Check the values
      </span>
    );
  }
  if (row.status === "fuzzy_pending") {
    const name = row.po_item?.name || row.invoice_item?.name || "item";
    return (
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => onDecision(key, "confirm")}
          disabled={busy}
          aria-label={`Confirm match for ${name}`}
          className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-50"
        >
          Confirm
        </button>
        <button
          type="button"
          onClick={() => onDecision(key, "reject")}
          disabled={busy}
          aria-label={`Reject match for ${name}`}
          className="rounded-lg border border-red-300 bg-white px-3 py-1.5 text-xs font-semibold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
        >
          Reject
        </button>
      </div>
    );
  }
  if (row.status === "fuzzy_confirmed") {
    return (
      <button
        type="button"
        onClick={() => onDecision(key, "reject")}
        disabled={busy}
        className="text-xs font-semibold text-red-700 underline-offset-2 hover:underline disabled:opacity-50"
      >
        Reject instead
      </button>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 text-xs text-slate-500">
      {row.status === "matched" ? (
        <>
          <EqualIcon className="h-3.5 w-3.5" />
          No action needed
        </>
      ) : (
        "No action needed"
      )}
    </span>
  );
}

export default function MatchTable({ rows, currency, busy, onDecision }: MatchTableProps) {
  const [onlyProblems, setOnlyProblems] = useState(false);

  const sortedRows = useMemo(() => [...rows].sort((a, b) => rowPriority(a) - rowPriority(b)), [rows]);
  const problemRows = sortedRows.filter(isProblemRow);
  const visibleRows = onlyProblems ? problemRows : sortedRows;

  return (
    <section className="card min-w-0" aria-labelledby="lines-heading">
      <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-start sm:justify-between sm:p-5">
        <div className="min-w-0">
          <h2 id="lines-heading" className="text-base font-semibold text-slate-900">
            Line item comparison
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Problem lines are shown first. Items are matched by name. Fuzzy matches need your
            Confirm or Reject. Different variants (capacity, size, colour) are never matched.
          </p>
        </div>
        <label className="inline-flex w-fit shrink-0 cursor-pointer items-center gap-2 whitespace-nowrap rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50">
          <input
            type="checkbox"
            checked={onlyProblems}
            onChange={(event) => setOnlyProblems(event.target.checked)}
            className="h-4 w-4 accent-indigo-600"
          />
          Show only problems
          <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-600">
            {problemRows.length}
          </span>
        </label>
      </div>

      {rows.length === 0 && (
        <div className="px-4 py-10 text-center text-sm text-slate-600 sm:px-6">
          <p className="font-semibold text-slate-900">No line items found</p>
          <p className="mt-1">
            Add lines in the editors below, then click Rerun comparison.
          </p>
        </div>
      )}

      {rows.length > 0 && visibleRows.length === 0 && (
        <div className="flex flex-col items-center gap-2 px-4 py-10 text-center sm:px-6">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-50 text-emerald-700">
            <CheckCircleIcon className="h-5 w-5" />
          </span>
          <p className="text-sm font-semibold text-slate-900">No problem lines</p>
          <p className="text-sm text-slate-600">Every line item matches your order.</p>
          <button
            type="button"
            onClick={() => setOnlyProblems(false)}
            className="btn-ghost mt-1"
          >
            Show all items
          </button>
        </div>
      )}

      {visibleRows.length > 0 && (
        <>
          {/* Desktop table */}
          <div className="hidden overflow-x-auto lg:block">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Item</th>
                  <th className="px-4 py-3">Ordered (qty × price = total)</th>
                  <th className="px-4 py-3">Billed (qty × price = total)</th>
                  <th className="px-4 py-3">Why it is flagged</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {visibleRows.map((row) => {
                  const diffs = new Map(row.differences.map((diff) => [diff.field, diff]));
                  const poName = row.po_item?.name || "(unnamed)";
                  const invoiceName = row.invoice_item?.name || "(unnamed)";
                  return (
                    <tr key={row.id} className="align-top">
                      <td className="px-4 py-4">
                        <StatusBadge
                          status={row.status}
                          similarity={row.similarity}
                          hasDifferences={row.differences.length > 0}
                        />
                      </td>
                      <td className="px-4 py-4">
                        <div className="min-w-0">
                          {row.po_item ? (
                            <p className="break-words font-semibold text-slate-900">
                              {poName}
                            </p>
                          ) : (
                            <p className="text-xs text-slate-400">No order line</p>
                          )}
                          {row.invoice_item && invoiceName !== poName && (
                            <p className="mt-0.5 break-words text-xs text-slate-600">
                              Billed as: <span className="font-medium text-slate-800">{invoiceName}</span>
                            </p>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-4">
                        {row.po_item ? (
                          <LineAmount item={row.po_item} diffs={diffs} currency={currency} />
                        ) : (
                          <span className="text-xs text-slate-400">Not on order</span>
                        )}
                      </td>
                      <td className="px-4 py-4">
                        {row.invoice_item ? (
                          <LineAmount item={row.invoice_item} diffs={diffs} currency={currency} />
                        ) : (
                          <span className="text-xs text-slate-400">Not on invoice</span>
                        )}
                      </td>
                      <td className="max-w-xs px-4 py-4">
                        <p className="break-words text-xs leading-relaxed text-slate-600">{row.reason}</p>
                        <DifferenceList differences={row.differences} currency={currency} />
                      </td>
                      <td className="px-4 py-4">
                        <RowActions row={row} busy={busy} onDecision={onDecision} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile / tablet cards */}
          <ul className="divide-y divide-slate-100 lg:hidden">
            {visibleRows.map((row) => {
              const diffs = new Map(row.differences.map((diff) => [diff.field, diff]));
              const poName = row.po_item?.name || "(unnamed)";
              const invoiceName = row.invoice_item?.name || "(unnamed)";
              return (
                <li key={row.id} className="flex min-w-0 flex-col gap-3 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="break-words text-sm font-semibold text-slate-900">
                        {row.po_item ? poName : invoiceName}
                      </p>
                      {row.po_item && row.invoice_item && invoiceName !== poName && (
                        <p className="mt-0.5 break-words text-xs text-slate-600">
                          Billed as: <span className="font-medium text-slate-800">{invoiceName}</span>
                        </p>
                      )}
                    </div>
                    <StatusBadge
                      status={row.status}
                      similarity={row.similarity}
                      hasDifferences={row.differences.length > 0}
                    />
                  </div>

                  <dl className="grid grid-cols-1 gap-2 rounded-xl bg-slate-50 p-3 sm:grid-cols-2">
                    <div className="min-w-0">
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Ordered
                      </dt>
                      <dd className="mt-1">
                        {row.po_item ? (
                          <LineAmount item={row.po_item} diffs={diffs} currency={currency} />
                        ) : (
                          <span className="text-xs text-slate-400">Not on order</span>
                        )}
                      </dd>
                    </div>
                    <div className="min-w-0">
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Billed
                      </dt>
                      <dd className="mt-1">
                        {row.invoice_item ? (
                          <LineAmount item={row.invoice_item} diffs={diffs} currency={currency} />
                        ) : (
                          <span className="text-xs text-slate-400">Not on invoice</span>
                        )}
                      </dd>
                    </div>
                  </dl>

                  <div className="min-w-0">
                    <p className="break-words text-xs leading-relaxed text-slate-600">{row.reason}</p>
                    <DifferenceList differences={row.differences} currency={currency} />
                  </div>

                  <RowActions row={row} busy={busy} onDecision={onDecision} />
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
