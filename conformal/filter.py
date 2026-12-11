"""Split-conformal context selection based only on retrieval and calibration scores.

For n calibration examples and miscoverage alpha, sort their nonconformity scores
in ascending order and set k = floor(alpha * (n + 1)). If k >= 1, q_hat is the
k-th smallest score (one-based); retain all candidate chunks whose conformity
score is >= q_hat. This lower order statistic is the finite-sample correction:
under exchangeability, the probability that the test example's gold score is
below q_hat is at most k/(n+1) <= alpha. Ties are retained together, making
coverage conservative. If alpha * (n + 1) < 1, q_hat is -infinity, so every
candidate is retained and a warning is attached.

The two score definitions treat larger scores as more conforming:
``any-gold`` uses the maximum score among gold chunks, while ``all-gold`` uses
the minimum. Missing gold chunks in a candidate set contribute -infinity.
"""

from __future__ import annotations

import math
import os
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

ScoreSource = Literal["dense_cosine", "fused_rrf", "cross_encoder"]
Nonconformity = Literal["any-gold", "all-gold"]
_VALID_SOURCES = {"dense_cosine", "fused_rrf", "cross_encoder"}
_VALID_NONCONFORMITY = {"any-gold", "all-gold"}


@dataclass(frozen=True)
class CalibrationExample:
    """Candidate chunk scores and gold chunk IDs for one exchangeable example."""

    scores: Mapping[str, float]
    gold_chunk_ids: frozenset[str]

    def __init__(self, scores: Mapping[str, float], gold_chunk_ids: Collection[str]):
        object.__setattr__(self, "scores", {str(key): float(value) for key, value in scores.items()})
        object.__setattr__(self, "gold_chunk_ids", frozenset(map(str, gold_chunk_ids)))


@dataclass(frozen=True)
class ConformalConfig:
    """Filter configuration. Cross-encoder model identifiers come from config/env."""

    score_source: ScoreSource = "dense_cosine"
    cross_encoder_model: str | None = None
    rrf_k: int = 60

    @classmethod
    def from_environment(cls) -> ConformalConfig:
        source = os.getenv("CONFORMAL_SCORE_SOURCE", "dense_cosine").strip().lower()
        model = os.getenv("CROSS_ENCODER_MODEL", "").strip() or None
        config = cls(score_source=source, cross_encoder_model=model)  # type: ignore[arg-type]
        config.validate()
        return config

    def validate(self) -> None:
        if self.score_source not in _VALID_SOURCES:
            raise ValueError(f"score_source must be one of {sorted(_VALID_SOURCES)}")
        if self.score_source == "cross_encoder" and not self.cross_encoder_model:
            raise ValueError(
                "CROSS_ENCODER_MODEL (or ConformalConfig.cross_encoder_model) is required "
                "when score_source='cross_encoder'."
            )
        if self.rrf_k <= 0:
            raise ValueError("rrf_k must be positive")


@dataclass(frozen=True)
class CalibrationResult:
    q_hat: float
    alpha: float
    n_calibration: int
    order_statistic_index: int | None
    score_source: ScoreSource
    nonconformity: Nonconformity
    warning: str | None = None


@dataclass(frozen=True)
class FilterResult:
    retained_chunks: list[dict[str, Any]]
    dropped_chunks: list[dict[str, Any]]
    q_hat: float
    alpha: float
    n_calibration: int
    score_source: ScoreSource
    abstained: bool
    abstain_reason: str | None = None
    warning: str | None = None


def _coerce_examples(
    examples: Sequence[CalibrationExample | Mapping[str, Any]],
) -> list[CalibrationExample]:
    normalized = []
    for example in examples:
        if isinstance(example, CalibrationExample):
            normalized.append(example)
        else:
            normalized.append(
                CalibrationExample(
                    scores=example["scores"],
                    gold_chunk_ids=example["gold_chunk_ids"],
                )
            )
    return normalized


def _validate_examples(examples: Sequence[CalibrationExample], *, calibration: bool) -> None:
    if not examples:
        raise ValueError("At least one calibration example is required.")
    for index, example in enumerate(examples):
        if not example.gold_chunk_ids:
            raise ValueError(f"Calibration example {index} has an empty gold chunk set.")
        if any(not math.isfinite(float(score)) for score in example.scores.values()):
            raise ValueError(f"Example {index} contains a non-finite score.")
        if calibration and not (example.gold_chunk_ids & example.scores.keys()):
            raise ValueError(
                f"Calibration example {index} has no gold chunk among its scored candidates; "
                "calibrate only on examples whose retrieval candidate set contains gold."
            )


def _gold_score(example: CalibrationExample, nonconformity: Nonconformity) -> float:
    gold_scores = [float(example.scores.get(chunk_id, -math.inf)) for chunk_id in example.gold_chunk_ids]
    return max(gold_scores) if nonconformity == "any-gold" else min(gold_scores)


def calibrate(
    calibration_examples: Sequence[CalibrationExample | Mapping[str, Any]],
    alpha: float,
    *,
    score_source: ScoreSource = "dense_cosine",
    nonconformity: Nonconformity = "any-gold",
) -> CalibrationResult:
    """Fit the lower-tail split-conformal threshold described in this module's docstring."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be strictly between 0 and 1.")
    if score_source not in _VALID_SOURCES:
        raise ValueError(f"score_source must be one of {sorted(_VALID_SOURCES)}")
    if nonconformity not in _VALID_NONCONFORMITY:
        raise ValueError(f"nonconformity must be one of {sorted(_VALID_NONCONFORMITY)}")
    calibration_examples = _coerce_examples(calibration_examples)
    _validate_examples(calibration_examples, calibration=True)
    if nonconformity == "all-gold":
        for index, example in enumerate(calibration_examples):
            missing = example.gold_chunk_ids - example.scores.keys()
            if missing:
                raise ValueError(
                    f"Calibration example {index} is missing scored all-gold chunks: "
                    f"{sorted(missing)}"
                )

    n = len(calibration_examples)
    k = math.floor(alpha * (n + 1))
    if k < 1:
        return CalibrationResult(
            q_hat=-math.inf,
            alpha=alpha,
            n_calibration=n,
            order_statistic_index=None,
            score_source=score_source,
            nonconformity=nonconformity,
            warning=(
                f"alpha*(n+1)={alpha * (n + 1):.6g} < 1; keep everything "
                "because the calibration set is too small for this alpha."
            ),
        )
    sorted_scores = sorted(_gold_score(example, nonconformity) for example in calibration_examples)
    return CalibrationResult(
        q_hat=sorted_scores[k - 1],
        alpha=alpha,
        n_calibration=n,
        order_statistic_index=k,
        score_source=score_source,
        nonconformity=nonconformity,
    )


def filter_context(
    calibration: CalibrationResult,
    candidate_chunks: Sequence[Mapping[str, Any]],
) -> FilterResult:
    """Keep every tied chunk with score >= q_hat; abstain if none remain."""
    retained: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for chunk in candidate_chunks:
        row = dict(chunk)
        source = row.get("score_source")
        if source is not None and source != calibration.score_source:
            raise ValueError(
                f"Candidate score_source={source!r} does not match calibrated "
                f"source={calibration.score_source!r}."
            )
        if "score" not in row:
            raise ValueError("Every candidate chunk must include a score.")
        score = float(row["score"])
        if not math.isfinite(score):
            raise ValueError("Candidate chunk scores must be finite.")
        if score >= calibration.q_hat:
            retained.append(row)
        else:
            dropped.append(row)
    abstained = not retained
    return FilterResult(
        retained_chunks=retained,
        dropped_chunks=dropped,
        q_hat=calibration.q_hat,
        alpha=calibration.alpha,
        n_calibration=calibration.n_calibration,
        score_source=calibration.score_source,
        abstained=abstained,
        abstain_reason="no_context_above_threshold" if abstained else None,
        warning=calibration.warning,
    )


def dense_cosine_scores(
    query_embedding: Sequence[float],
    candidate_embeddings: Mapping[str, Sequence[float]],
) -> dict[str, float]:
    """Compute cosine similarities without downloading or loading an embedding model."""
    query = [float(value) for value in query_embedding]
    if not query or any(not math.isfinite(value) for value in query):
        raise ValueError("query_embedding must contain finite values")
    query_norm = math.sqrt(sum(value * value for value in query))
    if query_norm == 0:
        raise ValueError("query_embedding must have non-zero norm")
    scores: dict[str, float] = {}
    for chunk_id, vector_values in candidate_embeddings.items():
        vector = [float(value) for value in vector_values]
        if len(vector) != len(query):
            raise ValueError(f"Embedding dimension mismatch for chunk {chunk_id!r}")
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            raise ValueError(f"Embedding for chunk {chunk_id!r} has zero norm")
        scores[str(chunk_id)] = sum(a * b for a, b in zip(query, vector, strict=True)) / (
            query_norm * norm
        )
    return scores


def fused_rrf_scores(
    rankings: Sequence[Sequence[str]], *, rrf_k: int = 60
) -> dict[str, float]:
    """Fuse ID rankings using the retrieval module's 1/(rrf_k + one-based rank) rule."""
    if rrf_k <= 0:
        raise ValueError("rrf_k must be positive")
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            key = str(chunk_id)
            scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank)
    return scores


class CrossEncoderScorer:
    """Lazy sentence-transformers CrossEncoder scoring, configured by model name."""

    def __init__(self, model_name: str, *, encoder: Any | None = None) -> None:
        if not model_name.strip():
            raise ValueError("A cross-encoder model name is required.")
        self.model_name = model_name.strip()
        self.encoder = encoder

    @classmethod
    def from_config(cls, config: ConformalConfig, *, encoder: Any | None = None):
        config.validate()
        if config.score_source != "cross_encoder":
            raise ValueError("CrossEncoderScorer requires score_source='cross_encoder'.")
        return cls(str(config.cross_encoder_model), encoder=encoder)

    def score(self, query: str, candidate_chunks: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        if self.encoder is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as error:
                raise RuntimeError(
                    "Cross-encoder scoring requires pip install -e '.[retrieval]'."
                ) from error
            self.encoder = CrossEncoder(self.model_name)
        pairs = [(query, str(chunk["text"])) for chunk in candidate_chunks]
        scores = self.encoder.predict(pairs)
        if len(scores) != len(candidate_chunks):
            raise ValueError("CrossEncoder returned a score count different from the candidate count.")
        return [
            {**dict(chunk), "score": float(score), "score_source": "cross_encoder"}
            for chunk, score in zip(candidate_chunks, scores, strict=True)
        ]


def _coverage(
    retained_ids: set[str], gold_ids: frozenset[str], nonconformity: Nonconformity
) -> bool:
    if nonconformity == "any-gold":
        return bool(retained_ids & gold_ids)
    return gold_ids <= retained_ids


def evaluate_filter(
    calibration_examples: Sequence[CalibrationExample | Mapping[str, Any]],
    test_examples: Sequence[CalibrationExample | Mapping[str, Any]],
    alphas: Sequence[float],
    *,
    score_source: ScoreSource = "dense_cosine",
    nonconformity: Nonconformity = "any-gold",
) -> dict[str, Any]:
    """Evaluate coverage and retained-set size against the matched-coverage fixed-k.

    For each alpha, fixed-k is the smallest global top-k whose empirical coverage
    is at least the conformal filter's empirical coverage. This comparison is a
    descriptive diagnostic; do not choose alpha or k on the held-out test set.
    """
    calibration_examples = _coerce_examples(calibration_examples)
    test_examples = _coerce_examples(test_examples)
    if not test_examples:
        raise ValueError("At least one test example is required.")
    _validate_examples(test_examples, calibration=False)
    if not alphas:
        raise ValueError("At least one alpha is required.")
    rows: list[dict[str, Any]] = []
    for alpha in alphas:
        fitted = calibrate(
            calibration_examples,
            float(alpha),
            score_source=score_source,
            nonconformity=nonconformity,
        )
        filtered = [
            filter_context(
                fitted,
                [
                    {"chunk_id": chunk_id, "score": score, "score_source": score_source}
                    for chunk_id, score in example.scores.items()
                ],
            )
            for example in test_examples
        ]
        conformal_covered = [
            _coverage(
                {str(chunk["chunk_id"]) for chunk in result.retained_chunks},
                example.gold_chunk_ids,
                nonconformity,
            )
            for result, example in zip(filtered, test_examples, strict=True)
        ]
        empirical_coverage = sum(conformal_covered) / len(test_examples)
        mean_kept = sum(len(result.retained_chunks) for result in filtered) / len(test_examples)
        max_candidates = max(len(example.scores) for example in test_examples)
        fixed_candidates: list[tuple[int, float, float]] = []
        for k in range(max_candidates + 1):
            covered = []
            kept_counts = []
            for example in test_examples:
                top_ids = {
                    chunk_id
                    for chunk_id, _ in sorted(
                        example.scores.items(), key=lambda pair: (-float(pair[1]), str(pair[0]))
                    )[:k]
                }
                covered.append(_coverage(top_ids, example.gold_chunk_ids, nonconformity))
                kept_counts.append(min(k, len(example.scores)))
            cov = sum(covered) / len(test_examples)
            mean_count = sum(kept_counts) / len(kept_counts)
            if cov >= empirical_coverage:
                fixed_candidates.append((k, cov, mean_count))
        fixed_k, fixed_coverage, fixed_mean = min(
            fixed_candidates, key=lambda row: (row[2], row[0])
        )
        rows.append(
            {
                "alpha": float(alpha),
                "q_hat": fitted.q_hat,
                "n_calibration": fitted.n_calibration,
                "empirical_coverage": empirical_coverage,
                "mean_chunks_kept": mean_kept,
                "abstentions": sum(result.abstained for result in filtered),
                "fixed_k": fixed_k,
                "fixed_k_empirical_coverage": fixed_coverage,
                "fixed_k_mean_chunks_kept": fixed_mean,
            }
        )
    primary = rows[0]
    return {
        "score_source": score_source,
        "nonconformity": nonconformity,
        "primary_alpha": primary["alpha"],
        "empirical_coverage": primary["empirical_coverage"],
        "mean_chunks_kept": primary["mean_chunks_kept"],
        "abstentions": primary["abstentions"],
        "coverage_vs_alpha": rows,
    }
