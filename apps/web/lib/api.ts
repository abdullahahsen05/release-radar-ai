const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export interface CreateScanResponse {
  scan_id: string;
  repo_id: string;
  status: string;
}

export interface ScanProgress {
  current_step: string | null;
  completed_steps: number;
  total_steps: number;
}

export interface ScanStatus {
  scan_id: string;
  repo_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  branch: string | null;
  progress: ScanProgress;
  started_at: string | null;
  finished_at: string | null;
  error_message: string | null;
  created_at: string;
}

export interface ScoringSignal {
  signal: string;
  points: number;
  detail: string;
}

export interface Finding {
  id: string;
  dependency_id: string | null;
  risk_level: "critical" | "high" | "medium" | "low" | "info";
  risk_score: number;
  finding_type: string;
  title: string;
  summary: string | null;
  reasoning: string | null;
  recommended_action: string | null;
  confidence: number | null;
  scoring_details: { signals?: ScoringSignal[] } | null;
}

export interface EvidenceChunk {
  id: string;
  dependency_id: string | null;
  source_type: string;
  source_url: string | null;
  chunk_text: string;
  extra: Record<string, unknown> | null;
}

export interface ReportFindingEvidence {
  source_type: string;
  source_url: string | null;
  snippet: string;
}

export interface ReportFinding {
  package: string | null;
  title: string;
  risk_level: Finding["risk_level"];
  risk_score: number;
  finding_type: string;
  summary: string | null;
  recommended_action: string | null;
  confidence: number | null;
  scoring_details: { signals?: ScoringSignal[] } | null;
  ai_note: string | null;
  evidence: ReportFindingEvidence[];
  affected_files: string[];
}

export interface Report {
  id: string;
  scan_id: string;
  title: string;
  executive_summary: string | null;
  markdown_report: string | null;
  json_report: {
    repo: string;
    generated_at: string;
    llm_provider: string;
    totals: {
      dependencies: number;
      findings: number;
      by_risk_level: Record<string, number>;
      evidence_chunks: number;
    };
    findings: ReportFinding[];
  } | null;
  created_at: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!response.ok) {
    let code = "unknown_error";
    let message = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      code = body?.error?.code ?? code;
      message = body?.error?.message ?? message;
    } catch {
      // non-JSON error body; keep defaults
    }
    throw new ApiError(response.status, code, message);
  }
  return response.json() as Promise<T>;
}

export function createScan(repoUrl: string, branch?: string) {
  return request<CreateScanResponse>("/api/v1/scans", {
    method: "POST",
    body: JSON.stringify({ repo_url: repoUrl, branch: branch || null }),
  });
}

export function getScan(scanId: string) {
  return request<ScanStatus>(`/api/v1/scans/${scanId}`);
}

export function getFindings(scanId: string) {
  return request<Finding[]>(`/api/v1/scans/${scanId}/findings`);
}

export function getEvidence(scanId: string) {
  return request<EvidenceChunk[]>(`/api/v1/scans/${scanId}/evidence`);
}

export function getReport(scanId: string) {
  return request<Report>(`/api/v1/scans/${scanId}/report`);
}

export function reportMarkdownUrl(scanId: string) {
  return `${API_BASE}/api/v1/scans/${scanId}/report.md`;
}
