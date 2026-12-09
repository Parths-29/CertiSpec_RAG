# Reference: `design_qa`

- Repository: `https://github.com/anniedoris/design_qa`
- Purpose: Multimodal benchmark for evaluating language models on engineering documentation, with rule extraction, comprehension, and compliance evaluation.
- License: no license found in the root `LICENSE` file.
- File layout: `dataset/` (documentation and task datasets), `eval/` (full evaluator plus task-specific metrics), `scripts/` (shared prompts and extraction/evaluation utilities), `docs/` (documentation and images), `README.md`, `requirements.txt`.
- Reuse vs. reimplement: Reuse the benchmark framing and task taxonomy for future evaluation design. Reimplement any parsers, prompts, metrics, and pipeline code against FS Rules and our own data model; do not copy code or benchmark assets.

**No license: reimplement from paper only / never redistribute data.** The checkout is local under the gitignored `_references/` directory. Do not copy code or redistribute data from this repository.
