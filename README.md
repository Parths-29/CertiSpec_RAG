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
