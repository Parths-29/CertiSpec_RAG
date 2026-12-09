import { resolveMockAsk } from "../mocks/askMocks";
import type {
  AskRequest,
  AskResponse,
  ErrorResponse,
  EvalRequest,
  EvalResponse,
  HealthResponse,
} from "../types/api";

const USE_MOCK = import.meta.env.VITE_USE_MOCK !== "false";
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(`HTTP ${status}: ${detail}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function isMockMode(): boolean {
  return USE_MOCK;
}

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const errBody = (await res.json()) as Partial<ErrorResponse>;
    if (typeof errBody.detail === "string" && errBody.detail.trim()) {
      return errBody.detail;
    }
  } catch {
    // Ignore non-JSON error body
  }
  return res.statusText || `HTTP ${res.status}`;
}

export async function askQuestion(request: AskRequest): Promise<AskResponse> {
  if (USE_MOCK) {
    return resolveMockAsk(request.question, request.coverage_alpha ?? 0.1);
  }

  const res = await fetch(`${API_BASE_URL}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as AskResponse;
}

export async function getHealth(): Promise<HealthResponse> {
  if (USE_MOCK) {
    return { status: "ok (mock)" };
  }

  const res = await fetch(`${API_BASE_URL}/health`);
  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as HealthResponse;
}

export async function runEvaluation(request: EvalRequest): Promise<EvalResponse> {
  if (USE_MOCK) {
    const alpha = request.coverage_alpha ?? 0.1;
    return {
      answer: "Evaluation accepted (mock)",
      cited_rule_ids: [],
      abstained: false,
      abstain_reason: null,
      confidence: null,
      coverage_alpha: alpha,
      retained_chunks: [],
      dropped_chunks: [],
      claims: [],
      calibration: {
        q_hat: 0.2,
        alpha,
        n_calibration: 240,
        corpus_version: "placeholder-fs-2026-mock",
      },
    };
  }

  const res = await fetch(`${API_BASE_URL}/eval`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as EvalResponse;
}
