# Reference: `conformal-rag-guardrails`

- Repository: `https://github.com/debu-sinha/conformal-rag-guardrails`
- Purpose: Research experiments for conformal hallucination detection and guardrails in RAG, including evaluation under temporal and cross-dataset distribution shifts.
- License: MIT (checked the root `LICENSE` file in the shallow checkout; missing files are reported as “none found”).
- File layout: `src/` (package and models), `tests/` (core tests), `experiments/` (experiment runners), `results/` (result JSON), `figures/`, `setup.py`, `requirements.txt`, `LICENSE`.
- Reuse vs. reimplement: Reuse the research questions around conformal guardrails, coverage, false positives, and distribution-shift audits. Reimplement methods and experiments for our rule corpus and claims; do not copy source code or results.

The checkout is local under the gitignored `_references/` directory. No reference code is copied into this repository.
