export type Dec = string | null;

export interface LineItem {
  id: string;
  name: string;
  quantity: Dec;
  unit_price: Dec;
  line_total: Dec;
  missing_fields: string[];
}

export interface DocumentData {
  document_type: "purchase_order" | "invoice";
  supplier: string | null;
  number: string | null;
  date: string | null;
  currency: string | null;
  items: LineItem[];
  tax: Dec;
  discount: Dec;
  total: Dec;
  missing_fields: string[];
  extraction_method: string;
  text_source: string | null;
  warnings: string[];
}

export type RowStatus =
  | "matched"
  | "fuzzy_pending"
  | "fuzzy_confirmed"
  | "missing_in_invoice"
  | "extra_in_invoice";

export interface FieldDiff {
  field: "unit_price" | "quantity" | "line_total";
  po_value: Dec;
  invoice_value: Dec;
  delta: Dec;
  line_impact: Dec;
  reason: string;
}

export interface MatchRow {
  id: string;
  status: RowStatus;
  po_item: LineItem | null;
  invoice_item: LineItem | null;
  similarity: number | null;
  differences: FieldDiff[];
  reason: string;
}

export interface Summary {
  items_matched: number;
  fuzzy_pending: number;
  price_differences: number;
  quantity_differences: number;
  line_total_differences: number;
  missing_items: number;
  extra_items: number;
  total_discrepancy: Dec;
  po_total: Dec;
  invoice_total: Dec;
  po_calculated_total: Dec;
  invoice_calculated_total: Dec;
  po_total_mismatch: boolean;
  invoice_total_mismatch: boolean;
  missing_values: number;
  status: "Matched" | "Review required";
  issues: string[];
}

export type DecisionValue = "confirm" | "reject";

export interface ComparisonResult {
  rows: MatchRow[];
  summary: Summary;
  decisions: Record<string, DecisionValue>;
}

export interface ComparisonResponse {
  comparison_id: string;
  created_at: string;
  updated_at: string;
  po_filename: string | null;
  invoice_filename: string | null;
  po: DocumentData;
  invoice: DocumentData;
  result: ComparisonResult;
}

export interface HistoryItem {
  comparison_id: string;
  created_at: string;
  updated_at: string;
  po_filename: string | null;
  invoice_filename: string | null;
  supplier: string | null;
  po_number: string | null;
  invoice_number: string | null;
  status: string;
  total_discrepancy: Dec;
}

export interface HealthInfo {
  status: string;
  llm_enabled: boolean;
  ocr_available: boolean;
  max_file_size_bytes: number;
}
