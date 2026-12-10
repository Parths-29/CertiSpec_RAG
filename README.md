# CertiSpec RAG

A research scaffold for grounded retrieval, rule citations, and answer verification. No product features are implemented yet.

## Architecture (planned)

```mermaid
flowchart LR
    User --> API
    API --> Retrieval
    Retrieval --> Ingest
    Retrieval --> Conformal
    Conformal --> Verify
    Verify --> API
    Retrieval --> Graph
    Finetune --> Retrieval
    Eval --> API
    Rules[(FS Rules PDF)] --> Ingest
```

## Project layout

The top-level packages and folders are placeholders for planned work. See [API contract](docs/api_contract.md) and [reference notes](docs/references/).

## Development

Requires Python 3.11. Install with `make install`; run `make test` and `make lint`. On Windows PowerShell, use `./scripts/tasks.ps1 -Task test`, `-Task lint`, `-Task openapi`, or `-Task download-rules` (optional `-Year` and `-Version`; defaults to 2026 v1.0).

## Phase 2.1 local workflow

Install ingestion, development, and retrieval dependencies with python -m pip install -e ".[dev,retrieval]". Run python -m ingest.parse_rules to generate ignored chunk and changelog JSONL files plus the ingest report at docs/ingest_report.md. Search a corpus with python -m retrieval.search --version 2026_v1.1 "query". The first hybrid search builds a FAISS index and may download BAAI/bge-small-en-v1.5; tests use synthetic fixtures and do not load the model or PDFs. Run the smoke test separately with python -m eval.smoke_retrieval --version 2026_v1.1; it is a smoke test, not a benchmark.

Ingested chunks under 10 tokens are marked `is_heading_like` and stay in JSONL, while retrieval and QA eligibility helpers exclude them. Use `python scripts/validate_ingest.py` after ingestion to append source-line, ID-continuity, and seeded sample checks to the ingest report. Dense embedding indexes can be selected with `--embedding-text plain` (default) or `--embedding-text augmented`; the smoke command accepts `--embedding-text both` to compare them.
