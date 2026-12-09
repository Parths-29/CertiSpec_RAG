/**
 * Exact wire-contract types matching docs/api_contract.md.
 */

export interface AskRequest {
  question: string;
  coverage_alpha: number;
}

export interface AskResponse {
  answer: string;
  cited_rule_ids: string[];
  retained_chunks: string[];
  dropped_claims: string[];
  abstained: boolean;
  confidence: number | null;
  coverage_alpha: number;
}

export interface HealthResponse {
  status: string;
}

export interface EvalRequest {
  questions: string[];
  coverage_alpha: number;
}

export interface EvalResponse {
  answer: string;
  cited_rule_ids: string[];
  retained_chunks: string[];
  dropped_claims: string[];
  abstained: boolean;
  confidence: number | null;
  coverage_alpha: number;
}

/**
 * UI-level inspection metadata used by the mock layer (and optional backend extensions)
 * to display chunk text, dropped chunks, claim statuses, and abstention reasons.
 */
export interface ChunkRecord {
  id: string;
  ruleId: string;
  section: string;
  score: number;
  status: "retained" | "dropped";
  excerpt: string;
}

export interface ClaimRecord {
  id: string;
  text: string;
  status: "supported" | "dropped";
  ruleIds: string[];
}

export interface AskDemoEnvelope {
  response: AskResponse;
  chunks: ChunkRecord[];
  claims: ClaimRecord[];
  abstainReason?: string;
  source: "mock" | "api";
}
