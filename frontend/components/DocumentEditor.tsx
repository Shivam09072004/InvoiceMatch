"use client";

import { extractionLabel, fieldLabel, makeId, textSourceLabel } from "./format";
import { AlertIcon, PlusIcon, TrashIcon } from "./icons";
import type { DocumentData, LineItem } from "./types";

interface DocumentEditorProps {
  title: string;
  filename: string | null;
  doc: DocumentData;
  dirty?: boolean;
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
  inputMode,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  missing?: boolean;
  mono?: boolean;
  ariaLabel: string;
  inputMode?: "text" | "decimal";
}) {
  return (
    <input
      type="text"
      aria-label={ariaLabel}
      inputMode={inputMode}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      placeholder={placeholder}
      className={`w-full min-w-0 rounded-lg border px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 ${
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
    <label className={`flex min-w-0 flex-col gap-1 ${className ?? ""}`}>
      <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-600">
        {label}
        {missing && (
          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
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
  dirty = false,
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
    <section className="card min-w-0 overflow-hidden" aria-label={`Edit ${title.toLowerCase()}`}>
      <div className="border-b border-slate-200 bg-slate-50/70 px-4 py-4 sm:px-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900">{title}</h2>
              {dirty && (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                  <AlertIcon className="h-3 w-3" />
                  Edited · not compared yet
                </span>
              )}
            </div>
            {filename && <p className="mt-0.5 break-all text-xs text-slate-500">{filename}</p>}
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

      <div className="px-4 pb-5 sm:px-5">
        {doc.warnings.length > 0 && (
          <div className="mt-4 space-y-1.5 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2.5 text-xs font-medium text-amber-900">
            {doc.warnings.map((warning, index) => (
              <p key={index} className="flex items-start gap-1.5">
                <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span className="min-w-0 break-words">{warning}</span>
              </p>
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
              inputMode="decimal"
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
              inputMode="decimal"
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
              inputMode="decimal"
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
              className="btn-secondary !px-2.5 !py-1.5 !text-xs"
            >
              <PlusIcon className="h-3.5 w-3.5" />
              Add line
            </button>
          </div>

          <div className="mt-2 space-y-3 sm:hidden">
            {doc.items.length === 0 && (
              <p className="rounded-xl border border-dashed border-slate-300 px-3 py-4 text-center text-xs text-slate-500">
                No line items. Use “Add line” to add one.
              </p>
            )}
            {doc.items.map((item, index) => (
              <div key={item.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold text-slate-600">Item {index + 1}</p>
                  <button
                    type="button"
                    onClick={() => removeItem(item.id)}
                    disabled={busy}
                    aria-label={`Remove item ${index + 1} from ${title.toLowerCase()}`}
                    title="Remove line"
                    className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                  >
                    <TrashIcon className="h-4 w-4" />
                  </button>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-2">
                  <Field label="Item name" missing={item.missing_fields.includes("name")} className="col-span-2">
                    <TextInput
                      ariaLabel={`${title} item ${index + 1} name`}
                      value={item.name}
                      onChange={(value) => updateItem(item.id, { name: value })}
                      placeholder="Item name"
                      missing={item.missing_fields.includes("name")}
                    />
                  </Field>
                  <Field label="Qty" missing={item.missing_fields.includes("quantity")}>
                    <TextInput
                      ariaLabel={`${title} item ${index + 1} quantity`}
                      value={item.quantity ?? ""}
                      onChange={(value) => updateItem(item.id, { quantity: emptyToNull(value) })}
                      placeholder="0"
                      missing={item.missing_fields.includes("quantity")}
                      mono
                      inputMode="decimal"
                    />
                  </Field>
                  <Field label="Unit price" missing={item.missing_fields.includes("unit_price")}>
                    <TextInput
                      ariaLabel={`${title} item ${index + 1} unit price`}
                      value={item.unit_price ?? ""}
                      onChange={(value) => updateItem(item.id, { unit_price: emptyToNull(value) })}
                      placeholder="0.00"
                      missing={item.missing_fields.includes("unit_price")}
                      mono
                      inputMode="decimal"
                    />
                  </Field>
                  <Field label="Line total" missing={item.missing_fields.includes("line_total")} className="col-span-2">
                    <TextInput
                      ariaLabel={`${title} item ${index + 1} line total`}
                      value={item.line_total ?? ""}
                      onChange={(value) => updateItem(item.id, { line_total: emptyToNull(value) })}
                      placeholder="0.00"
                      missing={item.missing_fields.includes("line_total")}
                      mono
                      inputMode="decimal"
                    />
                  </Field>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-2 hidden overflow-x-auto sm:block">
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
                        inputMode="decimal"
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
                        inputMode="decimal"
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
                        inputMode="decimal"
                      />
                    </td>
                    <td className="py-1 text-right">
                      <button
                        type="button"
                        onClick={() => removeItem(item.id)}
                        disabled={busy}
                        aria-label={`Remove item ${index + 1} from ${title.toLowerCase()}`}
                        title="Remove line"
                        className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                      >
                        <TrashIcon className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <p className="mt-4 text-xs leading-relaxed text-slate-500">
          Empty fields stay blank and are marked Missing. After you edit, click Rerun comparison to
          update the results.
        </p>
      </div>
    </section>
  );
}
