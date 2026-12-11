# Split-conformal context filtering

`conformal.filter` is a pure Python module. It consumes retrieval scores and gold chunk IDs; it does not call an LLM, load PDFs, or download a model. The optional cross-encoder helper is lazy and loads the configured sentence-transformers model only when its scorer is used.

## Calibration and coverage

Let `s_i` be the calibration conformity score for example `i`, with larger values indicating a better match. For `n` calibration examples and miscoverage level `alpha`, compute

```text
k = floor(alpha * (n + 1))
q_hat = the k-th smallest value among s_1, ..., s_n     (one-based k)
```

At test time, keep every candidate chunk whose score is `>= q_hat`. If `k < 1` (equivalently `alpha * (n + 1) < 1`), the module returns `q_hat = -infinity`, a warning, and keeps every candidate. Threshold ties are all kept. Under exchangeability, when calibration gold scores are represented in their retrieval candidate sets, the test gold score is below `q_hat` with probability at most `k/(n+1) <= alpha`; equality ties make coverage conservative. This is a marginal guarantee, not a per-question guarantee.

Calibration examples whose gold set has no scored candidate are rejected: a context filter cannot recover a chunk omitted by retrieval. Test examples can have missing gold candidates; those correctly count as uncovered during evaluation. The guarantee also depends on exchangeability, so corpus, section, and temporal shifts can reduce coverage.

Two nonconformity definitions are available:

- `any-gold`: the best gold score, `max(score(gold_chunk))`. Coverage means at least one gold chunk survives.
- `all-gold`: the worst gold score, `min(score(gold_chunk))`. Coverage means every gold chunk survives.

## Score sources

The filter accepts scores from `dense_cosine`, `fused_rrf`, or `cross_encoder`. Dense cosine and RRF helpers are implemented locally. Cross-encoder scoring uses `sentence_transformers.CrossEncoder`; configure its model name with `CROSS_ENCODER_MODEL` or `ConformalConfig.cross_encoder_model`. No model is instantiated until cross-encoder scoring is requested.

RRF scores are sums of reciprocal ranks (`1/(rrf_k + rank)`), not calibrated probabilities. For a fixed candidate pool they take a small set of rank-derived values, so a threshold can behave almost exactly like a fixed top-k rule, especially when many chunks have the same fused score. The evaluation API reports the mean number of conformal chunks kept beside the smallest fixed-k whose empirical test coverage is at least as high. This is a descriptive comparison; it is not a license to tune against the test set. The same table lets dense and cross-encoder scores be compared.

If no candidate chunk reaches the threshold, `filter_context` returns `abstained=true` and `abstain_reason="no_context_above_threshold"`.

## Evaluation API

`evaluate_filter(calibration_examples, test_examples, alphas, score_source=..., nonconformity=...)` returns primary-alpha empirical coverage, mean chunks kept, abstention count, and a `coverage_vs_alpha` table. Each table row includes `q_hat`, calibration size, empirical coverage, mean conformal set size, and the matched-coverage fixed-k and its mean set size. Calibration examples must be separate from test examples. Do not select an alpha using held-out test results.

All tests use synthetic score fixtures. No real rule data, PDFs, embedding model, or LLM is needed.
