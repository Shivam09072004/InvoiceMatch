import { formatAmount, formatQty } from "./format";
import type { DecisionValue, LineItem, MatchRow, RowStatus } from "./types";

interface MatchTableProps {
  rows: MatchRow[];
  busy: boolean;
  onDecision: (key: string, decision: DecisionValue) => void;
}

const STATUS_STYLE: Record<RowStatus, { label: string; className: string }> = {
  matched: {
    label: "Matched",
    className: "border-emerald-200 bg-emerald-100 text-emerald-800",
  },
  fuzzy_pending: {
    label: "Needs decision",
    className: "border-amber-200 bg-amber-100 text-amber-900",
  },
  fuzzy_confirmed: {
    label: "Fuzzy confirmed",
    className: "border-indigo-200 bg-indigo-100 text-indigo-800",
  },
  missing_in_invoice: {
    label: "Missing on invoice",
    className: "border-red-200 bg-red-100 text-red-800",
  },
  extra_in_invoice: {
    label: "Extra on invoice",
    className: "border-orange-200 bg-orange-100 text-orange-800",
  },
};

function itemNumbers(item: LineItem): string {
  return `${formatQty(item.quantity)} × ${formatAmount(item.unit_price)} = ${formatAmount(item.line_total)}`;
}

function keyFor(row: MatchRow): string | null {
  if (!row.po_item || !row.invoice_item) {
    return null;
  }
  return `${row.po_item.id}::${row.invoice_item.id}`;
}

export default function MatchTable({ rows, busy, onDecision }: MatchTableProps) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-200 px-5 py-4">
        <h2 className="text-base font-semibold text-slate-900">Line item comparison</h2>
        <p className="mt-1 text-sm text-slate-500">
          Items are matched by name. Fuzzy matches need Confirm or Reject. Different variants (capacity,
          size, color) are never matched.
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3 font-semibold">Status</th>
              <th className="px-4 py-3 font-semibold">Purchase order</th>
              <th className="px-4 py-3 font-semibold">Invoice</th>
              <th className="px-4 py-3 font-semibold">PO qty × price = total</th>
              <th className="px-4 py-3 font-semibold">Invoice qty × price = total</th>
              <th className="px-4 py-3 font-semibold">Reason</th>
              <th className="px-4 py-3 font-semibold">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-sm text-slate-500">
                  No line items were found in the documents. Add lines in the editors below.
                </td>
              </tr>
            )}
            {rows.map((row) => {
              const style = STATUS_STYLE[row.status];
              const key = keyFor(row);
              return (
                <tr key={row.id} className="align-top">
                  <td className="whitespace-nowrap px-4 py-3">
                    <span className={`inline-flex rounded-full border px-2 py-0.5 text-xs font-semibold ${style.className}`}>
                      {style.label}
                    </span>
                    {row.similarity !== null && (
                      <div className="mt-1 text-xs text-slate-500">
                        {Math.round(row.similarity * 100)}% similar
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {row.po_item ? row.po_item.name || "(unnamed)" : <span className="text-slate-400">—</span>}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {row.invoice_item ? (
                      row.invoice_item.name || "(unnamed)"
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-700">
                    {row.po_item ? itemNumbers(row.po_item) : "—"}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-700">
                    {row.invoice_item ? itemNumbers(row.invoice_item) : "—"}
                  </td>
                  <td className="max-w-xs px-4 py-3 text-xs leading-relaxed text-slate-600">{row.reason}</td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {row.status === "fuzzy_pending" && key && (
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => onDecision(key, "confirm")}
                          disabled={busy}
                          className="rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          Confirm
                        </button>
                        <button
                          type="button"
                          onClick={() => onDecision(key, "reject")}
                          disabled={busy}
                          className="rounded-lg bg-red-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                    {row.status === "fuzzy_confirmed" && key && (
                      <button
                        type="button"
                        onClick={() => onDecision(key, "reject")}
                        disabled={busy}
                        className="text-xs font-semibold text-red-700 hover:underline disabled:opacity-50"
                      >
                        Reject instead
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
