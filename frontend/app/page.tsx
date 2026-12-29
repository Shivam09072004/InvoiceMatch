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
import {
  AlertIcon,
  CheckCircleIcon,
  DownloadIcon,
  InfoIcon,
  RefreshIcon,
} from "@/components/icons";
import type {
  ComparisonResponse,
  DecisionValue,
  DocumentData,
  HealthInfo,
  HistoryItem,
} from "@/components/types";

type Busy = null | "compare" | "rerun" | "history";
type StepState = "done" | "active" | "todo";

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

function errorHint(message: string): string {
  if (/cannot reach|server|port 8000/i.test(message)) {
    return "Check your internet connection, then refresh the page and try again.";
  }
  if (/tesseract|ocr/i.test(message)) {
    return "Try again in a minute, or upload a digital PDF instead of a photo or scan.";
  }
  if (/larger than 8 mb/i.test(message)) {
    return "Reduce the file size to 8 MB or less, then upload again.";
  }
  return "Fix the file and try again. If it still fails, upload another copy of the document.";
}

function Stepper({ states }: { states: [StepState, StepState, StepState] }) {
  const steps = [
    { title: "Upload", text: "Add your order and invoice" },
    { title: "Review", text: "Check flagged differences" },
    { title: "Export", text: "Download the CSV" },
  ];
  return (
    <ol className="mt-5 grid gap-2 sm:grid-cols-3" aria-label="How it works">
      {steps.map((step, index) => {
        const state = states[index];
        return (
          <li
            key={step.title}
            aria-current={state === "active" ? "step" : undefined}
            className={`flex min-w-0 items-center gap-3 rounded-xl border px-3 py-2.5 ${
              state === "active"
                ? "border-indigo-300 bg-indigo-50"
                : state === "done"
                  ? "border-emerald-200 bg-emerald-50/70"
                  : "border-slate-200 bg-slate-50"
            }`}
          >
            <span
              aria-label={state === "done" ? `Step ${index + 1} done` : `Step ${index + 1}`}
              className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                state === "active"
                  ? "bg-indigo-600 text-white"
                  : state === "done"
                    ? "bg-emerald-600 text-white"
                    : "bg-white text-slate-500 ring-1 ring-slate-300"
              }`}
            >
              {state === "done" ? <CheckCircleIcon className="h-4 w-4" /> : index + 1}
            </span>
            <span className="min-w-0">
              <span
                className={`block text-sm font-semibold ${
                  state === "active"
                    ? "text-indigo-950"
                    : state === "done"
                      ? "text-emerald-900"
                      : "text-slate-700"
                }`}
              >
                {step.title}
              </span>
              <span className="block text-xs text-slate-600">{step.text}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

export default function HomePage() {
  const [data, setData] = useState<ComparisonResponse | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);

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
      setDirty(false);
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
      setDirty(false);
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
      setDirty(false);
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
        setDirty(false);
      }
      setNotice("Comparison removed from history.");
      await refreshHistory();
    } catch (err) {
      setError(errorMessage(err, "The comparison could not be removed."));
    }
  };

  const markEdited = (patch: Partial<ComparisonResponse>) => {
    setData((prev) => (prev ? { ...prev, ...patch } : prev));
    setDirty(true);
  };

  const currency = data ? data.po.currency || data.invoice.currency : null;
  const warnings: Array<{ label: string; text: string }> = data
    ? [
        ...data.po.warnings.map((text) => ({ label: "Purchase order", text })),
        ...data.invoice.warnings.map((text) => ({ label: "Invoice", text })),
      ]
    : [];
  const hasOcrWarning = warnings.some((warning) => warning.text.includes("OCR"));

  const needsReview = data ? data.result.summary.status !== "Matched" : false;
  const stepStates: [StepState, StepState, StepState] = data
    ? dirty || needsReview
      ? ["done", "active", "todo"]
      : ["done", "done", "active"]
    : ["active", "todo", "todo"];

  const serviceReady = health?.status === "ok";

  return (
    <div className="min-h-screen overflow-x-hidden invoice-shell">
      <header className="border-b border-slate-200 bg-white invoice-header">
        <div className="mx-auto max-w-6xl px-4 py-5 sm:px-6 sm:py-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex min-w-0 items-start gap-3">
              <span
                aria-hidden="true"
                className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-indigo-600 text-sm font-bold text-white shadow-sm invoice-logo"
              >
                IM
              </span>
              <div className="min-w-0">
                <p className="mb-1 text-[11px] font-bold uppercase tracking-[0.24em] text-cyan-600 invoice-kicker">
                  AP CONTROL CENTER
                </p>
                <h1 className="text-3xl font-black tracking-tight text-slate-900">InvoiceMatch</h1>
                <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-600 invoice-tagline">
                  Catch invoice errors before they reach your ledger.
                </p>
              </div>
            </div>
            {health && (
              <span
                className={`inline-flex w-fit shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
                  serviceReady
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-amber-300 bg-amber-50 text-amber-900"
                }`}
              >
                {serviceReady ? (
                  <CheckCircleIcon className="h-3.5 w-3.5" />
                ) : (
                  <AlertIcon className="h-3.5 w-3.5" />
                )}
                {serviceReady ? "Service is ready" : "Service is not ready"}
              </span>
            )}
          </div>

          <Stepper states={stepStates} />
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl min-w-0 gap-6 px-4 py-8 sm:px-6 lg:grid-cols-[minmax(0,1fr)_300px] invoice-main">
        <div className="flex min-w-0 flex-col gap-6">
          <UploadPanel busy={busy === "compare"} onCompare={handleCompare} />

          {error && (
            <div
              role="alert"
              className="flex items-start gap-3 rounded-2xl border border-red-300 bg-red-50 px-4 py-3.5 text-sm text-red-900"
            >
              <AlertIcon className="mt-0.5 h-5 w-5 shrink-0 text-red-700" />
              <div className="min-w-0">
                <p className="font-semibold">The comparison could not be completed</p>
                <p className="mt-0.5 break-words text-red-800">{error}</p>
                <p className="mt-1 text-xs text-red-700">{errorHint(error)}</p>
              </div>
            </div>
          )}
          {notice && !error && (
            <div
              role="status"
              className="flex items-start gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
            >
              <CheckCircleIcon className="mt-0.5 h-4 w-4 shrink-0" />
              <span className="min-w-0 break-words">{notice}</span>
            </div>
          )}

          {data ? (
            <>
              {warnings.length > 0 && (
                <div className="flex items-start gap-3 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3.5 text-sm text-amber-950">
                  <AlertIcon className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
                  <div className="min-w-0">
                    <p className="font-semibold">
                      {hasOcrWarning
                        ? "Some text was read from a scan or photo. Check every number."
                        : "Some text could not be read clearly. Check the fields below."}
                    </p>
                    <ul className="mt-2 space-y-1.5 text-xs leading-relaxed">
                      {warnings.map((warning, index) => (
                        <li key={index} className="break-words">
                          <span className="font-semibold">{warning.label}: </span>
                          {warning.text}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              <div className="card flex min-w-0 flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Comparing
                  </p>
                  <p className="mt-0.5 break-words text-sm font-semibold text-slate-900">
                    {data.po_filename ?? "Purchase order"}{" "}
                    <span className="font-normal text-slate-500">with</span>{" "}
                    {data.invoice_filename ?? "Invoice"}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Last compared {formatTimestamp(data.updated_at)}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {dirty && (
                    <span
                      role="status"
                      className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900"
                    >
                      <AlertIcon className="h-3.5 w-3.5" />
                      Changes not yet compared
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={handleRerun}
                    disabled={busy !== null}
                    className="btn-primary"
                  >
                    <RefreshIcon className="h-4 w-4" />
                    {busy === "rerun"
                      ? "Recalculating…"
                      : dirty
                        ? "Compare changes"
                        : "Rerun comparison"}
                  </button>
                  <a href={exportUrl(data.comparison_id)} download className="btn-secondary">
                    <DownloadIcon className="h-4 w-4" />
                    Export CSV
                  </a>
                </div>
              </div>

              <Dashboard result={data.result} currency={currency} />

              <MatchTable
                rows={data.result.rows}
                currency={currency}
                busy={busy !== null}
                onDecision={handleDecision}
              />

              <section className="grid min-w-0 gap-6">
                <DocumentEditor
                  title="Purchase order"
                  filename={data.po_filename}
                  doc={data.po}
                  dirty={dirty}
                  busy={busy !== null}
                  onChange={(po) => markEdited({ po })}
                />
                <DocumentEditor
                  title="Supplier invoice"
                  filename={data.invoice_filename}
                  doc={data.invoice}
                  dirty={dirty}
                  busy={busy !== null}
                  onChange={(invoice) => markEdited({ invoice })}
                />
              </section>

              <p className="flex items-start gap-2 text-xs leading-relaxed text-slate-600">
                <InfoIcon className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                <span>
                  You can edit any value, add or remove lines, or confirm and reject fuzzy matches.
                  After an edit, click Compare changes to recalculate. Export CSV uses the last
                  compared result.
                </span>
              </p>
            </>
          ) : (
            <section className="card flex flex-col items-center gap-2 px-6 py-10 text-center">
              <span className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                <InfoIcon className="h-6 w-6" />
              </span>
              <h2 className="text-base font-semibold text-slate-900">No comparison yet</h2>
              <p className="max-w-md text-sm leading-relaxed text-slate-600">
                Upload your purchase order and supplier invoice above, then click Compare documents.
                Not ready yet? Click “Try with sample invoice” to see how the result looks.
              </p>
            </section>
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

      <footer className="mx-auto max-w-6xl px-4 pb-8 text-xs text-slate-500 sm:px-6">
        InvoiceMatch · Files are processed on the server · Maximum 8 MB per file
      </footer>
    </div>
  );
}
