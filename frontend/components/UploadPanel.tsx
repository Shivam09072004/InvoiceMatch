"use client";

import { useEffect, useRef, useState } from "react";
import { formatFileSize } from "./format";
import { AlertIcon, FileIcon, SparkleIcon, UploadIcon, XIcon } from "./icons";

const MAX_BYTES = 8 * 1024 * 1024;
const PO_EXTENSIONS = [".pdf"];
const INVOICE_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];

const PROGRESS_MESSAGES = [
  "Reading the purchase order…",
  "Reading the supplier invoice…",
  "Matching line items…",
  "Checking prices, quantities and totals…",
];

interface UploadPanelProps {
  busy: boolean;
  onCompare: (poFile: File, invoiceFile: File) => void;
}

function extensionOf(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot).toLowerCase() : "";
}

function validateFile(file: File, allowed: string[], label: string): string | null {
  if (!allowed.includes(extensionOf(file.name))) {
    const types = allowed.map((ext) => ext.slice(1).toUpperCase()).join(", ");
    return `${label}: unsupported file type. Allowed types: ${types}.`;
  }
  if (file.size === 0) {
    return `${label}: the file is empty. Choose another file.`;
  }
  if (file.size > MAX_BYTES) {
    return `${label}: file is larger than 8 MB. Choose a smaller file.`;
  }
  return null;
}

interface FileDropProps {
  label: string;
  hint: string;
  accept: string;
  allowed: string[];
  file: File | null;
  isSample: boolean;
  disabled: boolean;
  onPick: (file: File | null) => void;
  onError: (message: string | null) => void;
}

function FileDrop({
  label,
  hint,
  accept,
  allowed,
  file,
  isSample,
  disabled,
  onPick,
  onError,
}: FileDropProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const acceptFile = (picked: File | null) => {
    if (!picked) {
      onPick(null);
      return;
    }
    const problem = validateFile(picked, allowed, label);
    if (problem) {
      onError(problem);
      return;
    }
    onError(null);
    onPick(picked);
  };

  const openPicker = () => {
    inputRef.current?.click();
  };

  return (
    <div
      className={`min-w-0 rounded-2xl border-2 border-dashed p-3 transition ${
        dragging && !disabled
          ? "border-indigo-500 bg-indigo-50"
          : file
            ? "border-slate-200 bg-slate-50/70"
            : "border-slate-300 bg-slate-50/50"
      }`}
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) {
          setDragging(true);
        }
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        if (disabled) {
          return;
        }
        const dropped = event.dataTransfer.files?.[0] ?? null;
        if (dropped) {
          acceptFile(dropped);
        }
      }}
    >
      <input
        ref={inputRef}
        id={`file-${label.toLowerCase().replace(/\s+/g, "-")}`}
        type="file"
        accept={accept}
        aria-label={`${label} file`}
        className="sr-only"
        disabled={disabled}
        onChange={(event) => {
          const picked = event.target.files?.[0] ?? null;
          acceptFile(picked);
          event.target.value = "";
        }}
      />

      {!file ? (
        <button
          type="button"
          onClick={openPicker}
          disabled={disabled}
          className="flex min-h-[168px] w-full flex-col items-center justify-center gap-2 rounded-xl px-4 py-6 text-center transition hover:bg-white disabled:cursor-not-allowed disabled:opacity-60"
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
            <UploadIcon className="h-5 w-5" />
          </span>
          <span className="text-sm font-semibold text-slate-900">{label}</span>
          <span className="text-xs leading-relaxed text-slate-500">
            Drag and drop here, or <span className="font-semibold text-indigo-700">choose a file</span>
          </span>
          <span className="text-[11px] text-slate-400">{hint}</span>
        </button>
      ) : (
        <div className="flex min-h-[168px] flex-col justify-between gap-3 rounded-xl bg-white p-4">
          <div className="flex min-w-0 items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <FileIcon className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
              <p className="mt-0.5 break-all text-sm font-semibold text-slate-900">{file.name}</p>
              <p className="mt-0.5 text-xs text-slate-500">{formatFileSize(file.size)}</p>
              {isSample && (
                <span className="mt-1.5 inline-flex rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                  Sample data
                </span>
              )}
            </div>
            <button
              type="button"
              onClick={() => {
                onError(null);
                onPick(null);
              }}
              disabled={disabled}
              aria-label={`Remove ${label.toLowerCase()}`}
              title={`Remove ${label.toLowerCase()}`}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 disabled:opacity-50"
            >
              <XIcon className="h-4 w-4" />
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={openPicker}
              disabled={disabled}
              className="btn-secondary !px-3 !py-1.5 !text-xs"
            >
              Change file
            </button>
            <span className="text-[11px] text-slate-400">{hint}</span>
          </div>
        </div>
      )}
    </div>
  );
}

export default function UploadPanel({ busy, onCompare }: UploadPanelProps) {
  const [poFile, setPoFile] = useState<File | null>(null);
  const [invoiceFile, setInvoiceFile] = useState<File | null>(null);
  const [poIsSample, setPoIsSample] = useState(false);
  const [invoiceIsSample, setInvoiceIsSample] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [sampleBusy, setSampleBusy] = useState(false);
  const [progressIndex, setProgressIndex] = useState(0);

  useEffect(() => {
    if (!busy) {
      setProgressIndex(0);
      return;
    }
    setProgressIndex(0);
    const timer = window.setInterval(() => {
      setProgressIndex((current) => Math.min(current + 1, PROGRESS_MESSAGES.length - 1));
    }, 4500);
    return () => window.clearInterval(timer);
  }, [busy]);

  const disabled = busy || sampleBusy;

  const handleCompare = () => {
    if (!poFile || !invoiceFile) {
      setLocalError("Choose both a purchase order and an invoice, then click Compare documents.");
      return;
    }
    const error =
      validateFile(poFile, PO_EXTENSIONS, "Purchase order") ??
      validateFile(invoiceFile, INVOICE_EXTENSIONS, "Invoice");
    if (error) {
      setLocalError(error);
      return;
    }
    setLocalError(null);
    onCompare(poFile, invoiceFile);
  };

  const handleSample = async () => {
    setLocalError(null);
    setSampleBusy(true);
    try {
      const [poResponse, invoiceResponse] = await Promise.all([
        fetch("/samples/po_standard.pdf"),
        fetch("/samples/invoice_price_diff.pdf"),
      ]);
      if (!poResponse.ok || !invoiceResponse.ok) {
        throw new Error("Sample files are not available.");
      }
      const [poBlob, invoiceBlob] = await Promise.all([poResponse.blob(), invoiceResponse.blob()]);
      const po = new File([poBlob], "sample_purchase_order.pdf", { type: "application/pdf" });
      const invoice = new File([invoiceBlob], "sample_invoice.pdf", { type: "application/pdf" });
      setPoFile(po);
      setInvoiceFile(invoice);
      setPoIsSample(true);
      setInvoiceIsSample(true);
      onCompare(po, invoice);
    } catch {
      setLocalError("The sample files could not be loaded. Upload your own files instead.");
    } finally {
      setSampleBusy(false);
    }
  };

  return (
    <section className="card min-w-0 p-4 sm:p-6" aria-labelledby="upload-heading">
      <div className="flex flex-col gap-1">
        <h2 id="upload-heading" className="text-lg font-semibold tracking-tight text-slate-900">
          Upload your two documents
        </h2>
        <p className="text-sm text-slate-600">
          Add the purchase order you sent and the invoice you received. Files up to 8 MB each.
        </p>
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-2">
        <FileDrop
          label="Purchase order"
          hint="PDF · max 8 MB"
          accept=".pdf,application/pdf"
          allowed={PO_EXTENSIONS}
          file={poFile}
          isSample={poIsSample}
          disabled={disabled}
          onPick={(file) => {
            setPoFile(file);
            setPoIsSample(false);
          }}
          onError={setLocalError}
        />
        <FileDrop
          label="Supplier invoice"
          hint="PDF, PNG or JPG · max 8 MB"
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          allowed={INVOICE_EXTENSIONS}
          file={invoiceFile}
          isSample={invoiceIsSample}
          disabled={disabled}
          onPick={(file) => {
            setInvoiceFile(file);
            setInvoiceIsSample(false);
          }}
          onError={setLocalError}
        />
      </div>

      {localError && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-800"
        >
          <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{localError}</span>
        </div>
      )}

      {busy && (
        <div
          role="status"
          aria-live="polite"
          className="mt-4 flex items-start gap-3 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3"
        >
          <span
            className="mt-0.5 h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-indigo-200 border-t-indigo-600"
            aria-hidden="true"
          />
          <div className="min-w-0">
            <p className="text-sm font-semibold text-indigo-900">{PROGRESS_MESSAGES[progressIndex]}</p>
            <p className="mt-0.5 text-xs text-indigo-800/80">
              Large or scanned files can take a little longer. Please keep this page open.
            </p>
          </div>
        </div>
      )}

      <div className="mt-4 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:flex-wrap sm:items-center">
        <button
          type="button"
          onClick={handleCompare}
          disabled={disabled || !poFile || !invoiceFile}
          className="btn-primary w-full sm:w-auto"
        >
          {busy ? "Comparing documents…" : "Compare documents"}
        </button>
        <button
          type="button"
          onClick={handleSample}
          disabled={disabled}
          className="btn-secondary w-full sm:w-auto"
        >
          <SparkleIcon className="h-4 w-4" />
          {sampleBusy ? "Loading sample files…" : "Try with sample invoice"}
        </button>
        {!busy && (poFile || invoiceFile) && (
          <button
            type="button"
            onClick={() => {
              setPoFile(null);
              setInvoiceFile(null);
              setPoIsSample(false);
              setInvoiceIsSample(false);
              setLocalError(null);
            }}
            disabled={disabled}
            className="btn-ghost w-full sm:w-auto"
          >
            Clear files
          </button>
        )}
      </div>
      <p className="mt-2 text-xs text-slate-500">
        “Try with sample invoice” uses sample files built into the app. No real company data is used.
      </p>
    </section>
  );
}
