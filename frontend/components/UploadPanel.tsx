"use client";

import { useRef, useState } from "react";

const MAX_BYTES = 8 * 1024 * 1024;
const PO_EXTENSIONS = [".pdf"];
const INVOICE_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"];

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
    return `${label}: the file is empty.`;
  }
  if (file.size > MAX_BYTES) {
    return `${label}: file is larger than 8 MB.`;
  }
  return null;
}

interface FilePickerProps {
  label: string;
  hint: string;
  accept: string;
  file: File | null;
  disabled: boolean;
  onPick: (file: File | null) => void;
}

function FilePicker({ label, hint, accept, file, disabled, onPick }: FilePickerProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-slate-900">{label}</p>
          <p className="mt-0.5 text-xs text-slate-500">{hint}</p>
        </div>
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={disabled}
          className="shrink-0 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          Choose file
        </button>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        disabled={disabled}
        onChange={(event) => {
          const picked = event.target.files?.[0] ?? null;
          onPick(picked);
          event.target.value = "";
        }}
      />
      <p className={`mt-3 truncate text-xs ${file ? "font-medium text-slate-700" : "text-slate-400"}`}>
        {file ? `${file.name} · ${(file.size / 1024).toFixed(0)} KB` : "No file selected."}
      </p>
    </div>
  );
}

export default function UploadPanel({ busy, onCompare }: UploadPanelProps) {
  const [poFile, setPoFile] = useState<File | null>(null);
  const [invoiceFile, setInvoiceFile] = useState<File | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  const handleCompare = () => {
    if (!poFile || !invoiceFile) {
      setLocalError("Choose both a purchase order and an invoice.");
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

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Upload documents</h2>
          <p className="mt-1 text-sm text-slate-500">
            Purchase order (PDF) and supplier invoice (PDF, PNG or JPG). Max 8 MB each.
          </p>
        </div>
        {busy && <span className="text-sm font-medium text-indigo-700">Comparing documents…</span>}
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <FilePicker
          label="Purchase order"
          hint="PDF · max 8 MB"
          accept=".pdf,application/pdf"
          file={poFile}
          disabled={busy}
          onPick={(file) => {
            setPoFile(file);
            setLocalError(null);
          }}
        />
        <FilePicker
          label="Supplier invoice"
          hint="PDF, PNG or JPG · max 8 MB"
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          file={invoiceFile}
          disabled={busy}
          onPick={(file) => {
            setInvoiceFile(file);
            setLocalError(null);
          }}
        />
      </div>

      {localError && (
        <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
          {localError}
        </p>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={handleCompare}
          disabled={busy || !poFile || !invoiceFile}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Comparing…" : "Compare documents"}
        </button>
        <button
          type="button"
          onClick={() => {
            setPoFile(null);
            setInvoiceFile(null);
            setLocalError(null);
          }}
          disabled={busy || (!poFile && !invoiceFile)}
          className="text-sm font-medium text-slate-600 hover:text-slate-900 disabled:opacity-40"
        >
          Clear files
        </button>
      </div>
    </section>
  );
}
