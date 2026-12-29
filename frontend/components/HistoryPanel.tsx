"use client";

import { exportUrl } from "./api";
import { formatSigned, formatTimestamp } from "./format";
import { AlertIcon, CheckCircleIcon, ClockIcon, DownloadIcon, TrashIcon } from "./icons";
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
    <section className="card min-w-0 p-4 lg:sticky lg:top-6" aria-labelledby="history-heading">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ClockIcon className="h-4 w-4 text-slate-500" />
          <h2 id="history-heading" className="text-base font-semibold text-slate-900">
            History
          </h2>
        </div>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
          {items.length}
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-500">Earlier comparisons, newest first.</p>

      {items.length === 0 ? (
        <div className="mt-4 rounded-xl border border-dashed border-slate-300 px-3 py-6 text-center">
          <p className="text-sm font-semibold text-slate-700">No saved comparisons yet</p>
          <p className="mt-1 text-xs leading-relaxed text-slate-500">
            Compare two documents and they will show here for you to reopen or export.
          </p>
        </div>
      ) : (
        <ul className="mt-3 space-y-2">
          {items.map((item) => {
            const active = item.comparison_id === activeId;
            const matched = item.status === "Matched";
            const StatusIcon = matched ? CheckCircleIcon : AlertIcon;
            return (
              <li
                key={item.comparison_id}
                className={`rounded-xl border p-3 transition ${
                  active ? "border-indigo-300 bg-indigo-50/70" : "border-slate-200 bg-white hover:border-slate-300"
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelect(item.comparison_id)}
                  disabled={busy}
                  aria-current={active ? "true" : undefined}
                  aria-label={`Open comparison: ${item.supplier || "Unknown supplier"}, ${item.status}`}
                  className="block w-full rounded-lg text-left disabled:opacity-60"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`inline-flex items-center gap-1 text-xs font-semibold ${
                        matched ? "text-emerald-700" : "text-amber-800"
                      }`}
                    >
                      <StatusIcon className="h-3.5 w-3.5 shrink-0" />
                      {item.status}
                    </span>
                    <span className="font-mono text-xs font-semibold text-slate-700">
                      {formatSigned(item.total_discrepancy)}
                    </span>
                  </div>
                  <p className="mt-1.5 break-words text-sm font-semibold text-slate-900">
                    {item.supplier || "Unknown supplier"}
                  </p>
                  <p className="break-words text-xs text-slate-600">
                    {item.po_number || "No PO number"} → {item.invoice_number || "No invoice number"}
                  </p>
                  <p className="mt-1 break-all text-[11px] text-slate-500">
                    {item.po_filename || "PO"} · {item.invoice_filename || "Invoice"}
                  </p>
                  <p className="text-[11px] text-slate-500">{formatTimestamp(item.updated_at)}</p>
                </button>
                <div className="mt-2 flex items-center justify-between gap-2 border-t border-slate-100 pt-2">
                  <a
                    href={exportUrl(item.comparison_id)}
                    download
                    className="inline-flex items-center gap-1 rounded-lg px-1.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                  >
                    <DownloadIcon className="h-3.5 w-3.5" />
                    Export CSV
                  </a>
                  <button
                    type="button"
                    onClick={() => onDelete(item.comparison_id)}
                    disabled={busy}
                    aria-label={`Remove comparison from ${item.supplier || "Unknown supplier"}`}
                    className="inline-flex items-center gap-1 rounded-lg px-1.5 py-1 text-[11px] font-medium text-slate-500 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                  >
                    <TrashIcon className="h-3.5 w-3.5" />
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
