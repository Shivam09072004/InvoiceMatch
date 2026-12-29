import type { Dec } from "./types";

export function formatAmount(value: Dec | undefined, currency?: string | null): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  const formatted = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(number);
  return currency ? `${currency} ${formatted}` : formatted;
}

export function formatSigned(value: Dec | undefined, currency?: string | null): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  const sign = number > 0 ? "+" : number < 0 ? "−" : "";
  const absolute = Math.abs(number);
  const formatted = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(absolute);
  return `${sign}${currency ? `${currency} ` : ""}${formatted}`;
}

export function formatQty(value: Dec | undefined): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  return String(number);
}

export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) {
    return "";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return date.toLocaleString(undefined, {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function fieldLabel(field: string): string {
  const labels: Record<string, string> = {
    supplier: "Supplier",
    number: "Number",
    date: "Date",
    currency: "Currency",
    tax: "Tax",
    discount: "Discount",
    total: "Total",
    items: "Items",
    name: "Item name",
    quantity: "Quantity",
    unit_price: "Unit price",
    line_total: "Line total",
  };
  return labels[field] ?? field;
}

export function extractionLabel(method: string): string {
  switch (method) {
    case "llm":
      return "LLM extraction";
    case "rules":
      return "Rule-based extraction";
    case "manual":
      return "Manual edit";
    default:
      return method;
  }
}

export function textSourceLabel(source: string | null): string {
  if (source === "ocr") {
    return "OCR text";
  }
  if (source === "pdfplumber") {
    return "Digital PDF text";
  }
  return "Text";
}

export function makeId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `line-${Date.now()}-${Math.round(Math.random() * 1_000_000)}`;
}
