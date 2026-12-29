"use client";

import { useCallback, useEffect, useState } from "react";
import Dashboard from "@/components/Dashboard";
import DocumentEditor from "@/components/DocumentEditor";
import HistoryPanel from "@/components/HistoryPanel";
import MatchTable from "@/components/MatchTable";
import UploadPanel from "@/components/UploadPanel";
import {
  compareFiles,
  deleteComparison,
  exportUrl,
  getComparison,
  getHealth,
  getHistory,
  rerunComparison,
} from "@/components/api";
import { formatTimestamp } from "@/components/format";
import type {
  ComparisonResponse,
  DecisionValue,
  DocumentData,
  HealthInfo,
  HistoryItem,
} from "@/components/types";

type Busy = null | "compare" | "rerun" | "history";

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export default function HomePage() {
  const [data, setData] = useState<ComparisonResponse | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const refreshHistory = useCallback(async () => {
    try {
      setHistory(await getHistory());
    } catch {
      // Keep the previous history list if the request fails.
    }
  }, []);

  useEffect(() => {
    void refreshHistory();
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, [refreshHistory]);

  const handleCompare = async (poFile: File, invoiceFile: File) => {
    setBusy("compare");
    setError(null);
    setNotice(null);
    try {
      const response = await compareFiles(poFile, invoiceFile);
      setData(response);
      setNotice("Comparison saved to history.");
      await refreshHistory();
    } catch (err) {
      setError(errorMessage(err, "The comparison failed."));
    } finally {
      setBusy(null);
    }
  };

  const runRerun = async (
    po: DocumentData,
    invoice: DocumentData,
    decisions: Record<string, DecisionValue>,
    message?: string,
  ) => {
    if (!data) {
      return;
    }
    setBusy("rerun");
    setError(null);
    setNotice(null);
    try {
      const response = await rerunComparison({
        comparison_id: data.comparison_id,
        po,
        invoice,
        decisions,
      });
      setData(response);
      setNotice(message ?? "Comparison recalculated and saved.");
      await refreshHistory();
    } catch (err) {
      setError(errorMessage(err, "The comparison could not be recalculated."));
    } finally {
      setBusy(null);
    }
  };

  const handleRerun = () => {
    if (data) {
      void runRerun(data.po, data.invoice, data.result.decisions);
    }
  };

  const handleDecision = (key: string, decision: DecisionValue) => {
    if (!data) {
      return;
    }
    const decisions = { ...data.result.decisions, [key]: decision };
    void runRerun(
      data.po,
      data.invoice,
      decisions,
      decision === "confirm" ? "Fuzzy match confirmed." : "Fuzzy match rejected.",
    );
  };

  const handleSelectHistory = async (id: string) => {
    setBusy("history");
    setError(null);
    setNotice(null);
    try {
      setData(await getComparison(id));
    } catch (err) {
      setError(errorMessage(err, "The saved comparison could not be loaded."));
    } finally {
      setBusy(null);
    }
  };

  const handleDeleteHistory = async (id: string) => {
    if (typeof window !== "undefined" && !window.confirm("Remove this comparison from history?")) {
      return;
    }
    setError(null);
    setNotice(null);
    try {
      await deleteComparison(id);
      if (data?.comparison_id === id) {
        setData(null);
      }
      setNotice("Comparison removed from history.");
      await refreshHistory();
    } catch (err) {
      setError(errorMessage(err, "The comparison could not be removed."));
    }
  };

  const currency = data ? data.po.currency || data.invoice.currency : null;
  const warnings: Array<{ label: string; text: string }> = data
    ? [
        ...data.po.warnings.map((text) => ({ label: "Purchase order", text })),
        ...data.invoice.warnings.map((text) => ({ label: "Invoice", text })),
      ]
    : [];
  const hasOcrWarning = warnings.some((warning) => warning.text.includes("OCR"));

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-sm font-bold text-white">
                IM
              </span>
              <h1 className="text-xl font-bold tracking-tight text-slate-900">InvoiceMatch</h1>
            </div>
            <p className="mt-2 text-sm text-slate-600">
              Compare a purchase order with a supplier invoice and flag differences.
            </p>
          </div>
          <div className="flex flex-wrap gap-2 text-xs">
            {health && (
              <>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-600">
                  Backend: {health.status === "ok" ? "online" : health.status}
                </span>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-600">
                  OCR: {health.ocr_available ? "ready" : "not found"}
                </span>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 font-medium text-slate-600">
                  LLM: {health.llm_enabled ? "enabled" : "off (rule-based)"}
                </span>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex min-w-0 flex-col gap-6">
          <UploadPanel busy={busy === "compare"} onCompare={handleCompare} />

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800"
            >
              <strong>Error: </strong>
              {error}
            </div>
          )}
          {notice && !error && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
              {notice}
            </div>
          )}

          {data ? (
            <>
              {warnings.length > 0 && (
                <div className="rounded-xl border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-amber-900">
                  <p className="font-semibold">
                    {hasOcrWarning ? "OCR warning: check every number" : "Extraction warning"}
                  </p>
                  <ul className="mt-2 space-y-1.5 text-xs leading-relaxed">
                    {warnings.map((warning, index) => (
                      <li key={index}>
                        <span className="font-semibold">{warning.label}: </span>
                        {warning.text}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
                <div className="min-w-0 text-sm text-slate-600">
                  <span className="font-semibold text-slate-900">
                    {data.po_filename ?? "Purchase order"}
                  </span>{" "}
                  compared with{" "}
                  <span className="font-semibold text-slate-900">
                    {data.invoice_filename ?? "Invoice"}
                  </span>
                  <span className="ml-2 whitespace-nowrap text-xs text-slate-400">
                    Updated {formatTimestamp(data.updated_at)}
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={handleRerun}
                    disabled={busy !== null}
                    className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {busy === "rerun" ? "Recalculating…" : "Rerun comparison"}
                  </button>
                  <a
                    href={exportUrl(data.comparison_id)}
                    download
                    className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Export CSV
                  </a>
                </div>
              </div>

              <Dashboard result={data.result} currency={currency} />

              <MatchTable rows={data.result.rows} busy={busy !== null} onDecision={handleDecision} />

              <section className="grid gap-6 xl:grid-cols-2">
                <DocumentEditor
                  title="Purchase order"
                  filename={data.po_filename}
                  doc={data.po}
                  accent="indigo"
                  busy={busy !== null}
                  onChange={(po) => setData((prev) => (prev ? { ...prev, po } : prev))}
                />
                <DocumentEditor
                  title="Supplier invoice"
                  filename={data.invoice_filename}
                  doc={data.invoice}
                  accent="sky"
                  busy={busy !== null}
                  onChange={(invoice) => setData((prev) => (prev ? { ...prev, invoice } : prev))}
                />
              </section>

              <p className="text-xs leading-relaxed text-slate-500">
                Edit any value, add or remove lines, or confirm/reject fuzzy matches. Then click Rerun
                comparison to recalculate. Export CSV uses the last recalculated result.
              </p>
            </>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white/70 px-6 py-10 text-center text-sm text-slate-500">
              Upload a purchase order and an invoice to see the comparison dashboard. You can try the
              sample files in the <code className="rounded bg-slate-100 px-1 py-0.5">samples/</code>{" "}
              folder.
            </div>
          )}
        </div>

        <aside className="min-w-0">
          <HistoryPanel
            items={history}
            activeId={data?.comparison_id ?? null}
            busy={busy !== null}
            onSelect={handleSelectHistory}
            onDelete={handleDeleteHistory}
          />
        </aside>
      </main>

      <footer className="mx-auto max-w-7xl px-4 pb-8 text-xs text-slate-400 sm:px-6">
        InvoiceMatch · Files stay on this machine · Max 8 MB per file
      </footer>
    </div>
  );
}
