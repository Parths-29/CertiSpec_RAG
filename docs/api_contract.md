# API contract v0.2

The response schema is shared by `/ask` and the future `/eval` result envelope. Endpoints remain stubs and return HTTP 501. For `/ask`, `coverage_alpha` in the request is represented as `calibration.alpha` in the response. `dropped_chunks` is limited to the first 20 records.

## CORS

The API allows `http://localhost:5173` by default. Set `CORS_ORIGINS` to a comma-separated list of allowed origins to configure it.

## `POST /ask`

Request:

```json
{"question": "What is the minimum ...?", "coverage_alpha": 0.1}
```

Response model (future):

```json
{
  "answer": "...",
  "cited_rule_ids": ["T.1.2"],
  "abstained": false,
  "abstain_reason": null,
  "confidence": 0.92,
  "coverage_alpha": 0.1,
  "retained_chunks": [{"chunk_id": "chunk-001", "rule_id": "T.1.2", "section": "T1 Definitions", "text": "...", "score": 0.92}],
  "dropped_chunks": [{"chunk_id": "chunk-002", "rule_id": "T.2.1", "score": 0.18, "reason": "Below threshold"}],
  "claims": [{"claim_id": "claim-001", "text": "...", "status": "supported", "support_score": 0.92, "source_chunk_ids": ["chunk-001"]}],
  "calibration": {"q_hat": 0.2, "alpha": 0.1, "n_calibration": 240, "corpus_version": "fs-2026-v1.1"}
}
```

`abstain_reason`, `confidence`, and `support_score` may be `null` when unavailable. `coverage_alpha` echoes the request value; `calibration.alpha` records the calibration level. `dropped_chunks` contains at most 20 entries.

## `GET /health`

Response: `{"status": "ok"}`.

## `POST /eval`

Request:

```json
{"questions": ["Question one", "Question two"], "coverage_alpha": 0.1}
```

The eventual evaluation result uses the v0.2 response envelope described above. The route currently returns the stub error below.

## Stub error for `/ask` and `/eval`

HTTP 501 response:

```json
{"detail": "Not implemented"}
```
