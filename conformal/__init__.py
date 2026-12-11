"""Pure split-conformal filtering helpers; this package makes no LLM calls."""

from conformal.filter import (
    CalibrationExample,
    CalibrationResult,
    ConformalConfig,
    FilterResult,
    ScoreSource,
    calibrate,
    dense_cosine_scores,
    evaluate_filter,
    filter_context,
    fused_rrf_scores,
)

__all__ = [
    "CalibrationExample",
    "CalibrationResult",
    "ConformalConfig",
    "FilterResult",
    "ScoreSource",
    "calibrate",
    "dense_cosine_scores",
    "evaluate_filter",
    "filter_context",
    "fused_rrf_scores",
]
