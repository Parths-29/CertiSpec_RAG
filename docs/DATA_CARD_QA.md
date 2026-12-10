# Synthetic QA data card

Status: not generated. `LLM_API_KEY` is not configured in the current process environment, so no provider requests, QA rows, rejection statistics, or API cost have been produced. The dry-run is limited to five chunks and 15 uncached calls (five generation plus ten validations).

## Provenance

Questions are intended to be generated from locally rebuilt rule chunks. Train, calibration, test_iid, and shift_section use FS Rules 2025 v1.1; shift_temporal uses FS Rules 2026 v1.1. Chunk text and PDFs stay local and gitignored. The public-release JSONL contains question, type, gold rule IDs, and corpus version only.

## Model, prompts, and generation date

- Default provider: Gemini (`LLM_PROVIDER=gemini`).
- Default model: `gemini-2.5-flash` (`LLM_MODEL` can override it).
- Generation date: pending a dry-run with a configured environment key.
- Prompt templates are stored in `qa/prompts/`.
- Successful provider responses are cached locally by model and prompt SHA-256; cache and usage logs are gitignored.

## Rejection statistics

No generation or validation calls have run; rejection rates are pending the five-chunk dry-run.

The code rejects a question containing a rule-ID pattern, a six-word copied span, or lexical Jaccard overlap at or above 0.50. Semantic near duplicates at cosine similarity 0.92 or above are removed within and across partitions. Answerable questions require validation for answerability from only the gold chunk(s), answer faithfulness, and natural team-member phrasing. Unanswerable questions are checked against the top 10 fused retrieval chunks for the source corpus.

## Known limitations

Synthetic questions may reflect model phrasing and may omit the variety of real team-member language. Rule IDs and changelog matches use exact strings; moved or renumbered rules can be missed. The generated partitions require expert review. Baseline retrieval performance is not used to filter answerable questions.

## Copyright

FSG's rules website states: “All documents, rules, and materials hosted on this website are protected by copyright law.” Its website notice also prohibits reuse or redistribution without express written permission. PDFs and chunk text are not redistributed; public release rows contain questions, rule IDs, and corpus version only. See `docs/DATA_POLICY.md`.
