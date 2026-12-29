import { formatAmount, formatSigned } from "./format";
import type { ComparisonResult } from "./types";

interface DashboardProps {
  result: ComparisonResult;
  currency: string | null;
}

type Tone = "good" | "amber" | "neutral";

const VALUE_TONE: Record<Tone, string> = {
  good: "text-emerald-700",
  amber: "text-amber-700",
  neutral: "text-slate-900",
};

function StatCard({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: string;
  hint: string;
  tone: Tone;
}) {
  return (
    <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 break-words text-2xl font-bold ${VALUE_TONE[tone]}`}>{value}</p>
      <p className="mt-1 text-xs text-slate-500">{hint}</p>
    </div>
  );
}

export default function Dashboard({ result, currency }: DashboardProps) {
  const summary = result.summary;
  const matched = summary.status === "Matched";
  const discrepancy = summary.total_discrepancy;
  const discrepancyIsZero = discrepancy === null || Number(discrepancy) === 0;

  const secondary = [
    { label: "Missing items", value: summary.missing_items, show: summary.missing_items > 0 },
    { label: "Extra items", value: summary.extra_items, show: summary.extra_items > 0 },
    { label: "Fuzzy matches awaiting decision", value: summary.fuzzy_pending, show: summary.fuzzy_pending > 0 },
    { label: "Missing values", value: summary.missing_values, show: summary.missing_values > 0 },
    { label: "Totals that do not add up", value: (summary.po_total_mismatch ? 1 : 0) + (summary.invoice_total_mismatch ? 1 : 0), show: summary.po_total_mismatch || summary.invoice_total_mismatch },
  ].filter((entry) => entry.show);

  return (
    <section className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <div
          className={`rounded-2xl border p-4 shadow-sm ${
            matched ? "border-emerald-200 bg-emerald-50" : "border-amber-300 bg-amber-50"
          }`}
        >
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Status</p>
          <p className={`mt-2 text-2xl font-bold ${matched ? "text-emerald-800" : "text-amber-900"}`}>
            {summary.status}
          </p>
          <p className="mt-1 text-xs text-slate-600">
            {matched
              ? "No differences were found."
              : `${summary.issues.length} point${summary.issues.length === 1 ? "" : "s"} need attention.`}
          </p>
        </div>

        <StatCard
          label="Items matched"
          value={String(summary.items_matched)}
          tone="neutral"
          hint={
            summary.fuzzy_pending > 0
              ? `${summary.fuzzy_pending} fuzzy match${summary.fuzzy_pending === 1 ? "" : "es"} still need a decision`
              : "Exact and confirmed fuzzy matches"
          }
        />
        <StatCard
          label="Price differences"
          value={String(summary.price_differences)}
          tone={summary.price_differences > 0 ? "amber" : "good"}
          hint="Unit price or line total differs"
        />
        <StatCard
          label="Quantity differences"
          value={String(summary.quantity_differences)}
          tone={summary.quantity_differences > 0 ? "amber" : "good"}
          hint="Quantity differs on matched items"
        />
        <StatCard
          label="Total discrepancy"
          value={formatSigned(discrepancy, currency)}
          tone={discrepancyIsZero ? "good" : "amber"}
          hint={
            summary.po_total !== null && summary.invoice_total !== null
              ? `Invoice ${formatAmount(summary.invoice_total, currency)} vs PO ${formatAmount(summary.po_total, currency)}`
              : "A total is missing on one document"
          }
        />
      </div>

      {secondary.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {secondary.map((entry) => (
            <span
              key={entry.label}
              className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-900"
            >
              {entry.label}: <strong>{entry.value}</strong>
            </span>
          ))}
        </div>
      )}

      {summary.issues.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">What needs attention</h2>
          <ul className="mt-3 space-y-2.5">
            {summary.issues.map((issue, index) => (
              <li key={index} className="flex gap-2.5 text-sm text-slate-700">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                <span>{issue}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
