import { resolveMockAsk } from "../mocks/askMocks";
import type {
  AskDemoEnvelope,
  AskRequest,
  AskResponse,
  ChunkRecord,
  ClaimRecord,
  EvalRequest,
  EvalResponse,
  HealthResponse,
} from "../types/api";

const USE_MOCK = import.meta.env.VITE_USE_MOCK !== "false";
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export function isMockMode(): boolean {
  return USE_MOCK;
}

export function getApiBaseUrl(): string {
  return API_BASE_URL;
}

/**
 * Converts a raw docs/api_contract.md AskResponse from the live backend
 * into the UI's AskDemoEnvelope without assuming backend-only extensions.
 */
function adaptApiAskResponse(payload: AskResponse): AskDemoEnvelope {
  const chunks: ChunkRecord[] = payload.retained_chunks.map((chunkId, idx) => ({
    id: chunkId,
    ruleId: payload.cited_rule_ids[idx] ?? "UNMAPPED",
    section: "Live API Retained Chunk",
    score: payload.confidence ?? 0,
    status: "retained",
    excerpt:
      "Chunk retrieved from live API. Backend contract currently returns chunk identifiers only.",
  }));

  const supportedClaims: ClaimRecord[] =
    payload.abstained || !payload.answer.trim()
      ? []
      : [
          {
            id: "api-answer-claim",
            text: payload.answer,
            status: "supported",
            ruleIds: payload.cited_rule_ids,
          },
        ];

  const droppedClaims: ClaimRecord[] = payload.dropped_claims.map((text, i) => ({
    id: `api-dropped-${i + 1}`,
    text,
    status: "dropped",
    ruleIds: [],
  }));

  return {
    response: payload,
    chunks,
    claims: [...supportedClaims, ...droppedClaims],
    abstainReason: payload.abstained
      ? "The backend abstained because verified rulebook evidence was insufficient at the requested coverage_alpha."
      : undefined,
    source: "api",
  };
}

export async function askQuestion(request: AskRequest): Promise<AskDemoEnvelope> {
  if (USE_MOCK) {
    return resolveMockAsk(request.question, request.coverage_alpha);
  }

  const res = await fetch(`${API_BASE_URL}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (errBody.detail) {
        detail = `${res.status}: ${errBody.detail}`;
      }
    } catch {
      // Ignore non-JSON error body
    }
    throw new Error(`POST /ask failed (${detail})`);
  }

  const data = (await res.json()) as AskResponse;
  return adaptApiAskResponse(data);
}

export async function getHealth(): Promise<HealthResponse> {
  if (USE_MOCK) {
    return { status: "ok (mock)" };
  }
  const res = await fetch(`${API_BASE_URL}/health`);
  if (!res.ok) {
    throw new Error(`GET /health failed (HTTP ${res.status})`);
  }
  return (await res.json()) as HealthResponse;
}

export async function runEvaluation(request: EvalRequest): Promise<EvalResponse> {
  if (USE_MOCK) {
    return {
      answer: "Evaluation accepted (mock)",
      cited_rule_ids: [],
      retained_chunks: [],
      dropped_claims: [],
      abstained: false,
      confidence: null,
      coverage_alpha: request.coverage_alpha,
    };
  }
  const res = await fetch(`${API_BASE_URL}/eval`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    throw new Error(`POST /eval failed (HTTP ${res.status})`);
  }
  return (await res.json()) as EvalResponse;
}
