/**
 * Exact wire-contract types matching docs/api_contract.md and docs/openapi.json (v0.2.0).
 */

export interface AskRequest {
  question: string;
  coverage_alpha?: number;
}

export interface RetainedChunk {
  chunk_id: string;
  rule_id: string;
  section: string;
  text: string;
  score: number;
}

export interface DroppedChunk {
  chunk_id: string;
  rule_id: string;
  score: number;
  reason: string;
}

export interface Claim {
  claim_id: string;
  text: string;
  status: string;
  support_score?: number | null;
  source_chunk_ids: string[];
}

export interface Calibration {
  q_hat: number;
  alpha: number;
  n_calibration: number;
  corpus_version: string;
}

export interface AskResponse {
  answer: string;
  cited_rule_ids: string[];
  abstained: boolean;
  abstain_reason: string | null;
  confidence: number | null;
  coverage_alpha: number;
  retained_chunks: RetainedChunk[];
  dropped_chunks: DroppedChunk[];
  claims: Claim[];
  calibration: Calibration;
}

export type HealthResponse = Record<string, string>;

export interface EvalRequest {
  questions: string[];
  coverage_alpha?: number;
}

export type EvalResponse = AskResponse;

export interface ErrorResponse {
  detail: string;
}
