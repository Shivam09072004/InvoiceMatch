import type { Dec } from "./types";

const CURRENCY_SYMBOLS: Record<string, string> = {
  INR: "₹",
  USD: "$",
  EUR: "€",
  GBP: "£",
  JPY: "¥",
  AUD: "A$",
  CAD: "C$",
  AED: "AED ",
  SAR: "SAR ",
};

function currencyPrefix(currency?: string | null): string {
  if (!currency) {
    return "";
  }
  const code = currency.trim().toUpperCase();
  return CURRENCY_SYMBOLS[code] ?? `${code} `;
}

function indianNumber(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatAmount(value: Dec | undefined, currency?: string | null): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  return `${currencyPrefix(currency)}${indianNumber(number)}`;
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
  return `${sign}${currencyPrefix(currency)}${indianNumber(Math.abs(number))}`;
}

export function formatQty(value: Dec | undefined): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  return new Intl.NumberFormat("en-IN").format(number);
}

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) {
    return "";
  }
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${Math.round(bytes / 1024)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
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

export function differenceLabel(field: string): string {
  switch (field) {
    case "unit_price":
      return "Unit price";
    case "quantity":
      return "Quantity";
    case "line_total":
      return "Line total";
    default:
      return fieldLabel(field);
  }
}

export function extractionLabel(method: string): string {
  switch (method) {
    case "llm":
      return "AI extraction";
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
    return "Scanned text (OCR)";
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
