"""Pure synthetic tests; no PDFs, network, or model downloads."""

from __future__ import annotations

import random

import pytest

from conformal.filter import (
    CalibrationExample,
    ConformalConfig,
    CrossEncoderScorer,
    calibrate,
    dense_cosine_scores,
    evaluate_filter,
    filter_context,
    fused_rrf_scores,
)


def example(gold_score: float, distractor_score: float | None = None) -> CalibrationExample:
    scores = {"gold": gold_score}
    if distractor_score is not None:
        scores["distractor"] = distractor_score
    return CalibrationExample(scores, {"gold"})


@pytest.mark.parametrize("alpha,n", [(0.1, 40), (0.2, 20), (0.25, 15), (0.4, 9)])
def test_exchangeable_simulation_has_finite_sample_coverage(alpha: float, n: int) -> None:
    rng = random.Random(91_117 + n)
    repetitions = 5000
    covered = 0
    for _ in range(repetitions):
        calibration_scores = [rng.random() for _ in range(n)]
        fitted = calibrate([example(score) for score in calibration_scores], alpha)
        test_gold_score = rng.random()
        selected = filter_context(fitted, [{"chunk_id": "gold", "score": test_gold_score}])
        covered += bool(selected.retained_chunks)

    empirical_coverage = covered / repetitions
    assert empirical_coverage >= 1 - alpha - 0.025


def test_distribution_shift_can_reduce_coverage() -> None:
    calibration = [example(0.6 + i / 250) for i in range(100)]
    fitted = calibrate(calibration, alpha=0.1)
    shifted_test = [example(0.05 + i / 1000) for i in range(100)]
    covered = sum(
        bool(filter_context(fitted, [{"chunk_id": "gold", "score": row.scores["gold"]}]).retained_chunks)
        for row in shifted_test
    )
    assert covered / len(shifted_test) < 0.1


def test_ties_are_kept_together() -> None:
    fitted = calibrate([example(0.5) for _ in range(9)], alpha=0.2)
    result = filter_context(
        fitted,
        [
            {"chunk_id": "at-threshold-a", "score": 0.5},
            {"chunk_id": "at-threshold-b", "score": 0.5},
            {"chunk_id": "below", "score": 0.49},
        ],
    )
    assert fitted.q_hat == 0.5
    assert [row["chunk_id"] for row in result.retained_chunks] == [
        "at-threshold-a",
        "at-threshold-b",
    ]
    assert [row["chunk_id"] for row in result.dropped_chunks] == ["below"]


def test_tiny_calibration_returns_keep_everything_warning() -> None:
    fitted = calibrate([example(0.7), example(0.8)], alpha=0.1)
    result = filter_context(fitted, [{"chunk_id": "low", "score": -0.5}])
    assert fitted.q_hat == float("-inf")
    assert fitted.warning and "keep everything" in fitted.warning
    assert [row["chunk_id"] for row in result.retained_chunks] == ["low"]


def test_smaller_alpha_lowers_threshold_and_keeps_more_chunks() -> None:
    calibration = [example(score) for score in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]]
    high_alpha = calibrate(calibration, alpha=0.3)
    low_alpha = calibrate(calibration, alpha=0.1)
    candidates = [{"chunk_id": str(i), "score": i / 10} for i in range(10)]
    high_result = filter_context(high_alpha, candidates)
    low_result = filter_context(low_alpha, candidates)
    assert low_alpha.q_hat <= high_alpha.q_hat
    assert len(low_result.retained_chunks) >= len(high_result.retained_chunks)


def test_any_gold_and_all_gold_use_max_and_min_gold_scores() -> None:
    rows = [CalibrationExample({"a": 0.2, "b": 0.9, "noise": 0.5}, {"a", "b"})]
    any_gold = calibrate(rows, 0.5, nonconformity="any-gold")
    all_gold = calibrate(rows, 0.5, nonconformity="all-gold")
    assert any_gold.q_hat == 0.9
    assert all_gold.q_hat == 0.2


def test_all_gold_calibration_requires_every_gold_chunk_score() -> None:
    with pytest.raises(ValueError, match="missing scored all-gold chunks"):
        calibrate(
            [CalibrationExample({"a": 0.9}, {"a", "b"})],
            0.2,
            nonconformity="all-gold",
        )


def test_abstention_reason_and_score_source_guard() -> None:
    fitted = calibrate([example(0.8) for _ in range(9)], 0.2, score_source="fused_rrf")
    result = filter_context(
        fitted, [{"chunk_id": "low", "score": 0.1, "score_source": "fused_rrf"}]
    )
    assert result.abstained
    assert result.abstain_reason == "no_context_above_threshold"
    with pytest.raises(ValueError, match="does not match calibrated source"):
        filter_context(fitted, [{"chunk_id": "wrong-source", "score": 0.9, "score_source": "dense_cosine"}])


def test_dense_rrf_and_configured_cross_encoder_score_sources() -> None:
    dense = dense_cosine_scores([1.0, 0.0], {"a": [1.0, 0.0], "b": [0.0, 1.0]})
    assert dense == {"a": 1.0, "b": 0.0}
    fused = fused_rrf_scores([["a", "b"], ["b", "a"]], rrf_k=10)
    assert fused["a"] == fused["b"]

    class FakeCrossEncoder:
        def predict(self, pairs):
            assert pairs == [("query", "first"), ("query", "second")]
            return [0.8, 0.2]

    config = ConformalConfig(score_source="cross_encoder", cross_encoder_model="fixture/model")
    scorer = CrossEncoderScorer.from_config(config, encoder=FakeCrossEncoder())
    ranked = scorer.score(
        "query",
        [{"chunk_id": "a", "text": "first"}, {"chunk_id": "b", "text": "second"}],
    )
    assert [row["score"] for row in ranked] == [0.8, 0.2]
    with pytest.raises(ValueError, match="CROSS_ENCODER_MODEL"):
        ConformalConfig(score_source="cross_encoder").validate()


def test_evaluation_returns_coverage_size_and_matched_fixed_k_table() -> None:
    calibration = [example(value) for value in [0.2, 0.4, 0.6, 0.8, 0.9, 0.95, 0.7, 0.75, 0.85]]
    test = [
        CalibrationExample({"gold": 0.9, "x": 0.2, "y": 0.1}, {"gold"}),
        CalibrationExample({"gold": 0.3, "x": 0.2, "y": 0.1}, {"gold"}),
    ]
    result = evaluate_filter(calibration, test, [0.1, 0.3])
    assert result["empirical_coverage"] == 1.0
    assert result["mean_chunks_kept"] >= 1.0
    assert len(result["coverage_vs_alpha"]) == 2
    for row in result["coverage_vs_alpha"]:
        assert row["fixed_k_empirical_coverage"] >= row["empirical_coverage"]
        assert "fixed_k_mean_chunks_kept" in row


def test_calibration_requires_gold_to_be_represented_in_candidate_scores() -> None:
    with pytest.raises(ValueError, match="no gold chunk among its scored candidates"):
        calibrate([CalibrationExample({"other": 0.8}, {"gold"})], 0.2)
