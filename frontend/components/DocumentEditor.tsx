"use client";

import { extractionLabel, fieldLabel, makeId, textSourceLabel } from "./format";
import type { DocumentData, LineItem } from "./types";

interface DocumentEditorProps {
  title: string;
  filename: string | null;
  doc: DocumentData;
  accent: "indigo" | "sky";
  busy?: boolean;
  onChange: (next: DocumentData) => void;
}

function emptyToNull(value: string): string | null {
  return value.trim() === "" ? null : value;
}

function TextInput({
  value,
  onChange,
  placeholder,
  missing,
  mono,
  ariaLabel,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  missing?: boolean;
  mono?: boolean;
  ariaLabel: string;
}) {
  return (
    <input
      type="text"
      aria-label={ariaLabel}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      placeholder={placeholder}
      className={`w-full rounded-lg border px-2.5 py-1.5 text-sm ${
        mono ? "font-mono" : ""
      } ${
        missing
          ? "border-amber-400 bg-amber-50 focus:border-amber-500"
          : "border-slate-300 bg-white focus:border-indigo-500"
      }`}
    />
  );
}

function Field({
  label,
  missing,
  className,
  children,
}: {
  label: string;
  missing?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <label className={`flex flex-col gap-1 ${className ?? ""}`}>
      <span className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
        {label}
        {missing && (
          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold normal-case tracking-normal text-amber-800">
            missing
          </span>
        )}
      </span>
      {children}
    </label>
  );
}

export default function DocumentEditor({
  title,
  filename,
  doc,
  accent,
  busy = false,
  onChange,
}: DocumentEditorProps) {
  const missing = new Set(doc.missing_fields);

  const setText = (field: "supplier" | "number" | "date" | "currency", value: string) => {
    onChange({ ...doc, [field]: emptyToNull(value) });
  };

  const setNumber = (field: "tax" | "discount" | "total", value: string) => {
    onChange({ ...doc, [field]: emptyToNull(value) });
  };

  const updateItem = (id: string, patch: Partial<LineItem>) => {
    onChange({
      ...doc,
      items: doc.items.map((item) => (item.id === id ? { ...item, ...patch } : item)),
    });
  };

  const addItem = () => {
    const newItem: LineItem = {
      id: makeId(),
      name: "",
      quantity: null,
      unit_price: null,
      line_total: null,
      missing_fields: ["name", "quantity", "unit_price", "line_total"],
    };
    onChange({ ...doc, items: [...doc.items, newItem] });
  };

  const removeItem = (id: string) => {
    onChange({ ...doc, items: doc.items.filter((item) => item.id !== id) });
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className={`border-b border-slate-200 px-5 py-4 ${accent === "indigo" ? "bg-indigo-50/60" : "bg-sky-50/60"}`}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-base font-semibold text-slate-900">{title}</h2>
            {filename && <p className="mt-0.5 truncate text-xs text-slate-500">{filename}</p>}
          </div>
          <div className="flex flex-wrap justify-end gap-1.5">
            <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600">
              {textSourceLabel(doc.text_source)}
            </span>
            <span className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600">
              {extractionLabel(doc.extraction_method)}
            </span>
          </div>
        </div>
      </div>

      <div className="px-5 pb-5">
        {doc.warnings.length > 0 && (
          <div className="mt-4 space-y-1.5 rounded-xl border border-amber-400 bg-amber-50 px-3 py-2.5 text-xs font-medium text-amber-900">
            {doc.warnings.map((warning, index) => (
              <p key={index}>{warning}</p>
            ))}
          </div>
        )}

        {doc.missing_fields.length > 0 && (
          <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <span className="font-semibold">Missing values (not guessed): </span>
            {doc.missing_fields.map(fieldLabel).join(", ")}
          </div>
        )}

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field label="Supplier" missing={missing.has("supplier")} className="col-span-2">
            <TextInput
              ariaLabel={`${title} supplier`}
              value={doc.supplier ?? ""}
              onChange={(value) => setText("supplier", value)}
              placeholder="Supplier name"
              missing={missing.has("supplier")}
            />
          </Field>
          <Field label="Number" missing={missing.has("number")}>
            <TextInput
              ariaLabel={`${title} number`}
              value={doc.number ?? ""}
              onChange={(value) => setText("number", value)}
              placeholder={doc.document_type === "purchase_order" ? "PO-1001" : "INV-2001"}
              missing={missing.has("number")}
            />
          </Field>
          <Field label="Date" missing={missing.has("date")}>
            <TextInput
              ariaLabel={`${title} date`}
              value={doc.date ?? ""}
              onChange={(value) => setText("date", value)}
              placeholder="YYYY-MM-DD"
              missing={missing.has("date")}
              mono
            />
          </Field>

          <Field label="Currency" missing={missing.has("currency")}>
            <TextInput
              ariaLabel={`${title} currency`}
              value={doc.currency ?? ""}
              onChange={(value) => setText("currency", value)}
              placeholder="INR"
              missing={missing.has("currency")}
            />
          </Field>
          <Field label="Tax" missing={missing.has("tax")}>
            <TextInput
              ariaLabel={`${title} tax`}
              value={doc.tax ?? ""}
              onChange={(value) => setNumber("tax", value)}
              placeholder="0.00"
              missing={missing.has("tax")}
              mono
            />
          </Field>
          <Field label="Discount" missing={missing.has("discount")}>
            <TextInput
              ariaLabel={`${title} discount`}
              value={doc.discount ?? ""}
              onChange={(value) => setNumber("discount", value)}
              placeholder="0.00"
              missing={missing.has("discount")}
              mono
            />
          </Field>
          <Field label="Total" missing={missing.has("total")}>
            <TextInput
              ariaLabel={`${title} total`}
              value={doc.total ?? ""}
              onChange={(value) => setNumber("total", value)}
              placeholder="0.00"
              missing={missing.has("total")}
              mono
            />
          </Field>
        </div>

        <div className="mt-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-900">Line items</h3>
            <button
              type="button"
              onClick={addItem}
              disabled={busy}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              + Add line
            </button>
          </div>

          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[560px] border-separate border-spacing-0 text-left text-xs">
              <thead>
                <tr className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  <th className="pb-1.5 pr-2 font-semibold">Item name</th>
                  <th className="w-24 pb-1.5 pr-2 font-semibold">Qty</th>
                  <th className="w-28 pb-1.5 pr-2 font-semibold">Unit price</th>
                  <th className="w-28 pb-1.5 pr-2 font-semibold">Line total</th>
                  <th className="w-16 pb-1.5" />
                </tr>
              </thead>
              <tbody>
                {doc.items.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-3 text-center text-xs text-slate-500">
                      No line items. Use “Add line” to add one.
                    </td>
                  </tr>
                )}
                {doc.items.map((item, index) => (
                  <tr key={item.id}>
                    <td className="py-1 pr-2">
                      <TextInput
                        ariaLabel={`${title} item ${index + 1} name`}
                        value={item.name}
                        onChange={(value) => updateItem(item.id, { name: value })}
                        placeholder="Item name"
                        missing={item.missing_fields.includes("name")}
                      />
                    </td>
                    <td className="py-1 pr-2">
                      <TextInput
                        ariaLabel={`${title} item ${index + 1} quantity`}
                        value={item.quantity ?? ""}
                        onChange={(value) => updateItem(item.id, { quantity: emptyToNull(value) })}
                        placeholder="0"
                        missing={item.missing_fields.includes("quantity")}
                        mono
                      />
                    </td>
                    <td className="py-1 pr-2">
                      <TextInput
                        ariaLabel={`${title} item ${index + 1} unit price`}
                        value={item.unit_price ?? ""}
                        onChange={(value) => updateItem(item.id, { unit_price: emptyToNull(value) })}
                        placeholder="0.00"
                        missing={item.missing_fields.includes("unit_price")}
                        mono
                      />
                    </td>
                    <td className="py-1 pr-2">
                      <TextInput
                        ariaLabel={`${title} item ${index + 1} line total`}
                        value={item.line_total ?? ""}
                        onChange={(value) => updateItem(item.id, { line_total: emptyToNull(value) })}
                        placeholder="0.00"
                        missing={item.missing_fields.includes("line_total")}
                        mono
                      />
                    </td>
                    <td className="py-1 text-right">
                      <button
                        type="button"
                        onClick={() => removeItem(item.id)}
                        disabled={busy}
                        className="rounded-lg px-2 py-1 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                      >
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <p className="mt-4 text-xs text-slate-500">
          Empty fields stay blank and are marked for review. Markers refresh after you click Rerun
          comparison.
        </p>
      </div>
    </section>
  );
}
