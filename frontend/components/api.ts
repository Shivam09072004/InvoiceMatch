import type {
  ComparisonResponse,
  DecisionValue,
  DocumentData,
  HealthInfo,
  HistoryItem,
} from "./types";

export class ApiError extends Error {}

async function readError(response: Response): Promise<string> {
  try {
    const data = await response.json();
    const detail = data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail)) {
      return detail
        .map((entry: { loc?: unknown[]; msg?: string }) => {
          const location = Array.isArray(entry.loc) ? entry.loc.filter((part) => part !== "body").join(".") : "";
          return location ? `${location}: ${entry.msg ?? "Invalid value"}` : entry.msg ?? "Invalid value";
        })
        .join("; ");
    }
  } catch {
    // Fall through to the generic message.
  }
  return `Request failed (HTTP ${response.status}). Check that the backend server is running.`;
}

async function requestJson<T>(input: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(input, init);
  } catch {
    throw new ApiError("Cannot reach the server. Check that the backend is running on port 8000.");
  }
  if (!response.ok) {
    throw new ApiError(await readError(response));
  }
  return (await response.json()) as T;
}

export async function getHealth(): Promise<HealthInfo> {
  return requestJson<HealthInfo>("/api/health");
}

export async function compareFiles(poFile: File, invoiceFile: File): Promise<ComparisonResponse> {
  const form = new FormData();
  form.append("po_file", poFile);
  form.append("invoice_file", invoiceFile);
  return requestJson<ComparisonResponse>("/api/compare", { method: "POST", body: form });
}

export async function rerunComparison(payload: {
  comparison_id: string | null;
  po: DocumentData;
  invoice: DocumentData;
  decisions: Record<string, DecisionValue>;
}): Promise<ComparisonResponse> {
  return requestJson<ComparisonResponse>("/api/compare/rerun", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getHistory(): Promise<HistoryItem[]> {
  return requestJson<HistoryItem[]>("/api/history");
}

export async function getComparison(comparisonId: string): Promise<ComparisonResponse> {
  return requestJson<ComparisonResponse>(`/api/history/${encodeURIComponent(comparisonId)}`);
}

export async function deleteComparison(comparisonId: string): Promise<void> {
  await requestJson<{ deleted: boolean }>(`/api/history/${encodeURIComponent(comparisonId)}`, {
    method: "DELETE",
  });
}

export function exportUrl(comparisonId: string): string {
  return `/api/history/${encodeURIComponent(comparisonId)}/export.csv`;
}
