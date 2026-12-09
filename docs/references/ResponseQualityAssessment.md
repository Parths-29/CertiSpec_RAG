# Reference: `ResponseQualityAssessment`

- Repository: `https://github.com/n4feng/ResponseQualityAssessment`
- Purpose: Research implementation for conditional conformal factuality and response-quality assessment in RAG; the README describes calibration, claim processing, data preparation, and retrieval components.
- License: no license found in the root `LICENSE` file.
- File layout: `conf/` (configuration), `data/` (raw, processed, and output data), `src/` (calibration, common, data processing/loading, RAG, subclaim processing, utilities), `main.py`, `README.md`, `requirement.txt`.
- Reuse vs. reimplement: Reuse the conceptual decomposition into claims, retrieval support, calibration, and selective response quality. Reimplement the pipeline and metrics for rule-grounded responses; no code or data are copied.

**No license: reimplement from paper only / never redistribute data.** The checkout is local under the gitignored `_references/` directory. Do not copy code or redistribute data from this repository.
