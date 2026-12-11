# Synthetic QA data card

Status: not generated; the latest provider check found `LLM_API_KEY` but stopped because `LLM_MODEL` is unset. No generation response, measured cost, or rejection rate is available. Full generation remains gated on an explicitly configured model and successful five-chunk dry-run review.

## Provenance

Questions are intended to be generated from locally rebuilt rule chunks. Train, calibration, test_iid, and shift_section use FS Rules 2025 v1.1; shift_temporal uses FS Rules 2026 v1.1. Chunk text and PDFs stay local and gitignored. The public-release JSONL contains question, type, gold rule IDs, and corpus version only.

## Model, prompts, and generation date

- Default provider: Gemini (`LLM_PROVIDER=gemini`).
- Generator model is selected explicitly with `LLM_MODEL`; no hard-coded runtime model fallback is used. `.env.example` shows `gemini-3.5-flash-lite` as a starting example.
- Validation uses `VALIDATOR_PROVIDER` and `VALIDATOR_MODEL` when configured. Otherwise it uses the generator model with separate validation prompts, and the CLI prints a warning.
- Generator and validator model names and the UTC run date are written automatically when generation or the five-chunk dry-run starts. Generation date is pending model configuration.
- Prompt templates are stored in `qa/prompts/`, including batched validators that receive up to 10 candidates per request.
- Successful provider responses are cached locally by model and prompt SHA-256; cache and usage logs are gitignored.
- `--max-calls` caps uncached API attempts per run; `--daily-cap` (or `QA_DAILY_CALL_CAP`) persists a UTC-day limit so generation can resume after the daily counter resets.
- The nominal plan is 1,690 generation calls and 260 batched validation calls (1,950 total) before retries or rejections.

## Rejection statistics

No generation or validation calls have run; rejection rates are pending the five-chunk dry-run.

The code rejects a question containing a rule-ID pattern, a six-word copied span, or lexical Jaccard overlap at or above 0.50. Semantic near duplicates at cosine similarity 0.92 or above are removed within and across partitions. Answerable questions require validation for answerability from only the gold chunk(s), answer faithfulness, and natural team-member phrasing. Unanswerable questions are checked against the top 10 fused retrieval chunks for the source corpus.

## Known limitations

Synthetic questions may reflect model phrasing and may omit the variety of real team-member language. Rule IDs and changelog matches use exact strings; moved or renumbered rules can be missed. The generated partitions require expert review. Baseline retrieval performance is not used to filter answerable questions.

## Copyright

FSG's rules website states: “All documents, rules, and materials hosted on this website are protected by copyright law.” Its website notice also prohibits reuse or redistribution without express written permission. PDFs and chunk text are not redistributed; public release rows contain questions, rule IDs, and corpus version only. See `docs/DATA_POLICY.md`.
