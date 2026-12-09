# Reference: `design_qa`

- Repository: `https://github.com/anniedoris/design_qa`
- Purpose: Multimodal benchmark for evaluating language models on engineering documentation, with rule extraction, comprehension, and compliance evaluation.
- License: none found (checked the root `LICENSE` file in the shallow checkout; missing files are reported as “none found”).
- File layout: `dataset/` (documentation and task datasets), `eval/` (full evaluator plus task-specific metrics), `scripts/` (shared prompts and extraction/evaluation utilities), `docs/` (documentation and images), `README.md`, `requirements.txt`.
- Reuse vs. reimplement: Reuse the benchmark framing and task taxonomy for future evaluation design. Reimplement any parsers, prompts, metrics, and pipeline code against FS Rules and our own data model; do not copy code or benchmark assets.

The checkout is local under the gitignored `_references/` directory. No reference code is copied into this repository.
