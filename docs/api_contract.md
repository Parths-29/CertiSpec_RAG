# API contract draft

Draft shapes for the scaffold. `retained_chunks` contains identifiers of evidence chunks included in the answer; `dropped_claims` contains unsupported claims removed during verification. `confidence` is nullable until confidence semantics are defined. `coverage_alpha` is the requested miscoverage level (0 to 1).

## `POST /ask`

Request:

```json
{"question": "What is the minimum ...?", "coverage_alpha": 0.1}
```

Response:

```json
{"answer": "...", "cited_rule_ids": ["T.1.2"], "retained_chunks": ["chunk-001"], "dropped_claims": [], "abstained": false, "confidence": 0.92, "coverage_alpha": 0.1}
```

## `GET /health`

Response: `{"status": "ok"}`.

## `POST /eval`

Request:

```json
{"questions": ["Question one", "Question two"], "coverage_alpha": 0.1}
```

Response (draft aggregate envelope):

```json
{"answer": "Evaluation accepted", "cited_rule_ids": [], "retained_chunks": [], "dropped_claims": [], "abstained": false, "confidence": null, "coverage_alpha": 0.1}
```

The `/eval` response is a placeholder contract shape, not an evaluation result. Both `/ask` and `/eval` currently return HTTP 501 with this JSON error body:

```json
{"detail": "Not implemented"}
```

This is the documented stub behavior until the endpoints are implemented.
