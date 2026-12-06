import type {
  HealthResponse,
  ProcurementAnalysisReport,
  RunSummaryItem,
} from "../types/procurement";

const API_BASE = "/api";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`);
  return handleResponse<HealthResponse>(res);
}

export async function fetchRuns(limit = 15): Promise<RunSummaryItem[]> {
  const res = await fetch(`${API_BASE}/runs?limit=${limit}`);
  return handleResponse<RunSummaryItem[]>(res);
}

export async function fetchRunById(runId: string): Promise<ProcurementAnalysisReport> {
  const res = await fetch(`${API_BASE}/runs/${encodeURIComponent(runId)}`);
  return handleResponse<ProcurementAnalysisReport>(res);
}

export async function runSyntheticDemo(): Promise<ProcurementAnalysisReport> {
  const res = await fetch(`${API_BASE}/demo/run`, { method: "POST" });
  return handleResponse<ProcurementAnalysisReport>(res);
}

export async function analyzeDocuments(
  projectName: string,
  specFile: File,
  bidFiles: File[]
): Promise<ProcurementAnalysisReport> {
  const form = new FormData();
  form.append("project_name", projectName);
  form.append("spec_file", specFile);
  for (const bf of bidFiles) {
    form.append("bid_files", bf);
  }
  const res = await fetch(`${API_BASE}/analyze`, {
    method: "POST",
    body: form,
  });
  return handleResponse<ProcurementAnalysisReport>(res);
}

export function getExportJsonUrl(runId: string): string {
  return `${API_BASE}/runs/${encodeURIComponent(runId)}/export/json`;
}

export function getExportCsvUrl(runId: string): string {
  return `${API_BASE}/runs/${encodeURIComponent(runId)}/export/csv`;
}
