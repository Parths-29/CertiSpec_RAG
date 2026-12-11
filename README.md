# CertiSpec RAG

**Grounded answers for Formula Student rules, with citations, calibrated context selection, and explicit abstention.**

CertiSpec RAG is a research project for answering Formula Student rulebook questions from retrieved rule text. It is designed to keep source references attached to claims, identify when context is insufficient, and evaluate retrieval and coverage without treating a plausible answer as a supported one.

![CertiSpec RAG architecture](docs/assets/architecture.svg)

## What is in the repository

| Area | Purpose | Current state |
| --- | --- | --- |
| `ingest/` | Parse local rule PDFs into rule-aware chunks and changelogs | Phase 2.1 implementation |
| `retrieval/` | BM25, dense BGE embeddings, and reciprocal-rank fusion | Phase 2.1 implementation |
| `conformal/` | Split-conformal context filtering and abstention signals | Pure module; no LLM calls |
| `verify/` | Check answer claims against retrieved rules | Scaffold |
| `graph/` | Rule links and cross-reference structure | Scaffold |
| `qa/` | Cached provider adapter and synthetic QA generation | Research tooling; full generation remains gated |
| `api/` | FastAPI contract and health endpoint | `/ask` and `/eval` are stubs returning 501 |
| `eval/` | Retrieval and conformal evaluation helpers | Synthetic tests and smoke evaluation |

The PDF rules and processed text are local inputs. They are not committed. See [Data policy](docs/DATA_POLICY.md), the [QA data card](docs/DATA_CARD_QA.md), and the [API contract](docs/api_contract.md).

## Architecture

```mermaid
flowchart LR
    Q[Team question] --> API[FastAPI]
    API --> R[Hybrid retrieval]
    PDF[(Local rules PDF)] --> I[PDFPlumber ingestion]
    I --> C[(Rule-aware chunks)]
    C --> R
    R --> S[Score by dense, BM25, and RRF]
    S --> CF[Split-conformal context filter]
    CF --> V[Claim and citation verification]
    V --> A[Answer or abstain]
    A --> API
    E[Offline evaluation] -. measures .-> R
    E -. measures .-> CF
    E -. measures .-> V
```

## Quick start

Requires Python 3.11.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,retrieval]"
```

Download rule PDFs to the ignored `data/raw/` folder and build local chunks:

```powershell
python scripts/download_rules.py --year 2026 --version 1.1
python -m ingest.parse_rules
```

Search an indexed corpus:

```powershell
python -m retrieval.search --version 2026_v1.1 "What are the accumulator inspection requirements?"
```

The first dense search may download `BAAI/bge-small-en-v1.5` and create a local FAISS index. To compare plain and context-augmented embedding text, run:

```powershell
python -m eval.smoke_retrieval --version 2026_v1.1 --embedding-text both
```

This is labelled a retrieval smoke test, not a benchmark. Small synthetic fixtures drive unit tests; they do not download models or use real PDFs.

## Conformal context filtering

The pure module calibrates a score threshold from held-out examples, then retains all candidates at or above the threshold. It supports `any-gold` (at least one gold chunk survives) and `all-gold` (every gold chunk survives), plus dense cosine, fused RRF, and configured CrossEncoder scores. If no candidate survives, it returns `no_context_above_threshold` so the caller can abstain.

```python
from conformal.filter import CalibrationExample, calibrate, filter_context

calibration = [
    CalibrationExample({"rule-a": 0.82, "rule-b": 0.44}, {"rule-a"}),
    CalibrationExample({"rule-c": 0.73, "rule-d": 0.31}, {"rule-c"}),
    # Add a representative, held-out calibration sample.
]
threshold = calibrate(calibration, alpha=0.25, score_source="dense_cosine")
result = filter_context(
    threshold,
    [{"chunk_id": "rule-x", "score": 0.91}, {"chunk_id": "rule-y", "score": 0.27}],
)
```

For the exact finite-sample quantile, assumptions, RRF caveat, and evaluation return shape, see [Conformal filtering](docs/conformal.md).

## Development checks

```powershell
make test
make lint
pre-commit run --all-files
```

PowerShell users can run equivalent tasks with `./scripts/tasks.ps1 -Task test`, `lint`, `openapi`, or `download-rules`. Rule versions are explicit: the download script uses only documented PDF URLs.

## Data, copyright, and reproducibility

- PDFs, parsed chunks, indexes, generated QA rows, caches, and model artifacts stay local and gitignored.
- Public QA release rows contain questions, question types, rule IDs, and corpus versions; chunk text and gold answers are rebuilt locally.
- LLM credentials are read from the process environment or ignored repo-root `.env`; never commit credentials.
- Synthetic QA generation is capped and cached. Do not start full generation until the dry-run, cost estimate, and validation canaries are reviewed.

See [DATA_POLICY.md](docs/DATA_POLICY.md) for the release and copyright policy.

## Project status

The current focus is measuring retrieval quality and calibrating which context to pass to later verification. `/ask` and `/eval` remain explicit stubs; this repository does not yet provide an end-to-end answer service.

## License

MIT. See [LICENSE](LICENSE).
