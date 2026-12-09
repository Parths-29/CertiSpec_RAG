# Reference: `ResponseQualityAssessment`

- Repository: `https://github.com/n4feng/ResponseQualityAssessment`
- Purpose: Research implementation for conditional conformal factuality and response-quality assessment in RAG; the README describes calibration, claim processing, data preparation, and retrieval components.
- License: none found (checked the root `LICENSE` file in the shallow checkout; missing files are reported as “none found”).
- File layout: `conf/` (configuration), `data/` (raw, processed, and output data), `src/` (calibration, common, data processing/loading, RAG, subclaim processing, utilities), `main.py`, `README.md`, `requirement.txt`.
- Reuse vs. reimplement: Reuse the conceptual decomposition into claims, retrieval support, calibration, and selective response quality. Reimplement the pipeline and metrics for rule-grounded responses; no code or data are copied.

The checkout is local under the gitignored `_references/` directory. No reference code is copied into this repository.
