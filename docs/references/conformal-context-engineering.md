# Reference: `conformal-context-engineering`

- Repository: `https://github.com/hltcoe/conformal-context-engineering`
- Purpose: Supplementary material for research on conformal context engineering in RAG, including relevance labeling and LLM scoring prompts with sample inputs/outputs.
- License: MIT (checked the root `LICENSE` file in the shallow checkout; missing files are reported as “none found”).
- File layout: `prompts/` (relevance-labeling and LLM-scoring prompts), `examples/` (example JSON input/output), `README.md`, `LICENSE`.
- Reuse vs. reimplement: Reuse the idea of calibrating context selection using relevance/factuality judgments and the separation of labeling from scoring. Reimplement scoring, calibration, and prompt integration for our rule chunks and API contract.

The checkout is local under the gitignored `_references/` directory. No reference code is copied into this repository.
