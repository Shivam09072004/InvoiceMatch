"use client";

import { exportUrl } from "./api";
import { formatSigned, formatTimestamp } from "./format";
import type { HistoryItem } from "./types";

interface HistoryPanelProps {
  items: HistoryItem[];
  activeId: string | null;
  busy: boolean;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
}

export default function HistoryPanel({ items, activeId, busy, onSelect, onDelete }: HistoryPanelProps) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm lg:sticky lg:top-6">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold text-slate-900">History</h2>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
          {items.length}
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-500">Saved comparisons on this machine.</p>

      {items.length === 0 ? (
        <p className="mt-4 rounded-xl border border-dashed border-slate-200 px-3 py-6 text-center text-xs text-slate-500">
          No comparisons yet.
        </p>
      ) : (
        <ul className="mt-3 space-y-2">
          {items.map((item) => {
            const active = item.comparison_id === activeId;
            const matched = item.status === "Matched";
            return (
              <li
                key={item.comparison_id}
                className={`rounded-xl border p-3 ${
                  active ? "border-indigo-300 bg-indigo-50/70" : "border-slate-200 bg-white"
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelect(item.comparison_id)}
                  disabled={busy}
                  className="block w-full text-left disabled:opacity-60"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`inline-flex items-center gap-1.5 text-xs font-semibold ${
                        matched ? "text-emerald-700" : "text-amber-700"
                      }`}
                    >
                      <span className={`h-2 w-2 rounded-full ${matched ? "bg-emerald-500" : "bg-amber-500"}`} />
                      {item.status}
                    </span>
                    <span className="font-mono text-xs text-slate-600">
                      {formatSigned(item.total_discrepancy)}
                    </span>
                  </div>
                  <p className="mt-1.5 truncate text-sm font-semibold text-slate-900">
                    {item.supplier || "Unknown supplier"}
                  </p>
                  <p className="truncate text-xs text-slate-500">
                    {item.po_number || "No PO number"} → {item.invoice_number || "No invoice number"}
                  </p>
                  <p className="mt-1 truncate text-[11px] text-slate-400">
                    {item.po_filename || "PO"} · {item.invoice_filename || "Invoice"}
                  </p>
                  <p className="truncate text-[11px] text-slate-400">{formatTimestamp(item.updated_at)}</p>
                </button>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <a
                    href={exportUrl(item.comparison_id)}
                    download
                    className="text-[11px] font-semibold text-indigo-700 hover:underline"
                  >
                    Export CSV
                  </a>
                  <button
                    type="button"
                    onClick={() => onDelete(item.comparison_id)}
                    disabled={busy}
                    className="text-[11px] font-medium text-slate-400 hover:text-red-700 disabled:opacity-50"
                  >
                    Remove
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
