# Reference: `conformal-rag`

- Repository: `https://github.com/aimalrehman92/conformal-rag`
- Purpose: Implementation for conformal factuality control in multi-hop RAG, including claim decomposition, claim-level factuality verification, split-conformal calibration, claim filtering, and reliability/selectivity evaluation.
- License: MIT (checked the root `LICENSE` file in the shallow checkout; missing files are reported as “none found”).
- File layout: `conf/` (configurations), `data/` (raw/processed/output data), `src/` (calibration, common utilities, data processing/loading, RAG, subclaims), `main.py`, requirements files, `LICENSE`.
- Reuse vs. reimplement: Reuse the claim-level filtering and calibration concepts, plus reliability/selectivity evaluation. Reimplement retrieval, claim verification, calibration, and evaluation for FS rule IDs and our interfaces.

The checkout is local under the gitignored `_references/` directory. No reference code is copied into this repository.
