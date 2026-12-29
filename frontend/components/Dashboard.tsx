import { formatAmount, formatSigned } from "./format";
import { AlertIcon, CheckCircleIcon, EqualIcon, NotEqualIcon, FileIcon } from "./icons";
import type { ComparisonResult } from "./types";

interface DashboardProps {
  result: ComparisonResult;
  currency: string | null;
}

type Tone = "good" | "amber" | "neutral";

const VALUE_TONE: Record<Tone, string> = {
  good: "text-emerald-700",
  amber: "text-amber-800",
  neutral: "text-slate-900",
};

function StatCard({
  label,
  value,
  hint,
  tone,
  icon,
}: {
  label: string;
  value: string;
  hint: string;
  tone: Tone;
  icon: "equal" | "notEqual" | "file";
}) {
  const Icon = icon === "equal" ? EqualIcon : icon === "notEqual" ? NotEqualIcon : FileIcon;
  return (
    <div className="flex min-w-0 flex-col rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-center gap-2">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
          <Icon className="h-4 w-4" />
        </span>
        <p className="text-xs font-semibold text-slate-600">{label}</p>
      </div>
      <p className={`mt-2 break-words text-2xl font-bold tracking-tight ${VALUE_TONE[tone]}`}>
        {value}
      </p>
      <p className="mt-1 text-xs leading-relaxed text-slate-500">{hint}</p>
    </div>
  );
}

interface BannerCopy {
  headline: string;
  detail: string;
}

function bannerCopy(result: ComparisonResult, currency: string | null): BannerCopy {
  const summary = result.summary;
  const discrepancy = summary.total_discrepancy;
  const hasTotals = summary.po_total !== null && summary.invoice_total !== null;
  const diff = discrepancy === null ? null : Number(discrepancy);
  const diffIsNumber = diff !== null && Number.isFinite(diff);

  if (hasTotals && diffIsNumber && diff !== 0) {
    const direction = diff > 0 ? "higher" : "lower";
    const amount = formatAmount(String(Math.abs(diff)), currency);
    return {
      headline: `Invoice is ${amount} ${direction} than your order`,
      detail: `Your order total is ${formatAmount(summary.po_total, currency)}. The invoice total is ${formatAmount(summary.invoice_total, currency)}.`,
    };
  }

  if (summary.status === "Matched") {
    return {
      headline: "Invoice matches your purchase order",
      detail: "No differences were found. You can export the result as a CSV file.",
    };
  }

  if (hasTotals) {
    const count = summary.issues.length;
    return {
      headline: "Invoice total matches your order",
      detail: `${count} other point${count === 1 ? "" : "s"} need${count === 1 ? "s" : ""} your review before you pay.`,
    };
  }

  return {
    headline: "Review needed",
    detail: "A total is missing on one document, so the totals could not be compared. Check the fields below.",
  };
}

export default function Dashboard({ result, currency }: DashboardProps) {
  const summary = result.summary;
  const matched = summary.status === "Matched";
  const discrepancy = summary.total_discrepancy;
  const discrepancyIsZero = discrepancy === null || Number(discrepancy) === 0;
  const banner = bannerCopy(result, currency);

  const secondary = [
    { label: "Missing items", value: summary.missing_items, show: summary.missing_items > 0 },
    { label: "Extra items", value: summary.extra_items, show: summary.extra_items > 0 },
    {
      label: "Fuzzy matches awaiting decision",
      value: summary.fuzzy_pending,
      show: summary.fuzzy_pending > 0,
    },
    { label: "Missing values", value: summary.missing_values, show: summary.missing_values > 0 },
    {
      label: "Totals that do not add up",
      value: (summary.po_total_mismatch ? 1 : 0) + (summary.invoice_total_mismatch ? 1 : 0),
      show: summary.po_total_mismatch || summary.invoice_total_mismatch,
    },
  ].filter((entry) => entry.show);

  return (
    <section className="flex min-w-0 flex-col gap-4" aria-label="Comparison summary">
      <div
        className={`flex items-start gap-3 rounded-2xl border p-4 sm:p-5 ${
          matched ? "border-emerald-200 bg-emerald-50" : "border-amber-300 bg-amber-50"
        }`}
        role="status"
      >
        <span
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${
            matched ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800"
          }`}
        >
          {matched ? <CheckCircleIcon className="h-5 w-5" /> : <AlertIcon className="h-5 w-5" />}
        </span>
        <div className="min-w-0">
          <p
            className={`text-xs font-semibold uppercase tracking-wide ${
              matched ? "text-emerald-800" : "text-amber-900"
            }`}
          >
            {matched ? "All matched" : "Needs review"}
          </p>
          <h2
            className={`mt-0.5 break-words text-lg font-bold tracking-tight sm:text-xl ${
              matched ? "text-emerald-950" : "text-amber-950"
            }`}
          >
            {banner.headline}
          </h2>
          <p className={`mt-1 text-sm ${matched ? "text-emerald-900" : "text-amber-900"}`}>
            {banner.detail}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard
          label="Items matched"
          value={String(summary.items_matched)}
          tone="neutral"
          icon="equal"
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
          icon={summary.price_differences > 0 ? "notEqual" : "equal"}
          hint="Lines where unit price or line total differs"
        />
        <StatCard
          label="Quantity differences"
          value={String(summary.quantity_differences)}
          tone={summary.quantity_differences > 0 ? "amber" : "good"}
          icon={summary.quantity_differences > 0 ? "notEqual" : "equal"}
          hint="Matched items with a different quantity"
        />
        <StatCard
          label="Total difference"
          value={formatSigned(discrepancy, currency)}
          tone={discrepancyIsZero ? "good" : "amber"}
          icon={discrepancyIsZero ? "equal" : "notEqual"}
          hint={
            summary.po_total !== null && summary.invoice_total !== null
              ? `Invoice ${formatAmount(summary.invoice_total, currency)} vs order ${formatAmount(summary.po_total, currency)}`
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
              <AlertIcon className="h-3.5 w-3.5 shrink-0" />
              {entry.label}: <strong>{entry.value}</strong>
            </span>
          ))}
        </div>
      )}

      {summary.issues.length > 0 && (
        <div className="card p-4 sm:p-5">
          <h3 className="text-base font-semibold text-slate-900">What to check</h3>
          <ul className="mt-3 space-y-2.5">
            {summary.issues.map((issue, index) => (
              <li key={index} className="flex items-start gap-2.5 text-sm leading-relaxed text-slate-700">
                <AlertIcon className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span className="min-w-0 break-words">{issue}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
