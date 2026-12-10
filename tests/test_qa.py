"""Small offline fixtures for QA policy, adapters, and public-release shape."""

import json

import pytest

from eval.baseline import evaluate_partition
from qa.generate import (
    SemanticDeduplicator,
    _release_record,
    lexical_overlap,
    quality_reasons,
    run_dry_run,
    target_call_plan,
)
from qa.llm import CachedLLM, CallBudgetExceeded, LLMResult


class FakeAdapter:
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, prompt: str, model: str, max_output_tokens: int) -> LLMResult:
        self.calls += 1
        return LLMResult("{}", model, 10, 5, 0.0001)


def test_quality_rules_reject_rule_ids_copied_spans_and_high_overlap() -> None:
    chunk = "Teams must submit a detailed electrical system form before the competition begins."

    assert "question_contains_rule_id" in quality_reasons(
        "What does T3.2.1 require our team to submit?", [chunk]
    )
    assert "copies_six_word_span" in quality_reasons(
        "What must teams submit a detailed electrical system form before competition?", [chunk]
    )
    assert "lexical_overlap_over_threshold" in quality_reasons(chunk, [chunk])
    assert lexical_overlap("How do we register the driver?", [chunk]) < 0.50


def test_semantic_deduplication_uses_injected_synthetic_vectors() -> None:
    def encoder(texts: list[str]):
        return [[0.0, 1.0] if "different" in text else [1.0, 0.0] for text in texts]

    deduplicator = SemanticDeduplicator(threshold=0.92, encoder=encoder)

    assert deduplicator.accept("first phrase")
    assert not deduplicator.accept("similar wording")
    assert deduplicator.accept("different topic")


def test_llm_cache_and_budget_are_offline_and_never_store_key(tmp_path) -> None:
    adapter = FakeAdapter()
    client = CachedLLM(
        provider="gemini",
        model="fake-model",
        max_calls=1,
        adapter=adapter,
        cache_dir=tmp_path / "cache",
        usage_log=tmp_path / "usage.jsonl",
        interval_seconds=0,
    )

    first = client.complete("fixture prompt")
    second = client.complete("fixture prompt")

    assert first.text == second.text == "{}"
    assert second.cache_hit
    assert adapter.calls == 1
    with pytest.raises(CallBudgetExceeded):
        client.complete("different uncached prompt")
    usage = [json.loads(line) for line in (tmp_path / "usage.jsonl").read_text().splitlines()]
    assert usage[0]["prompt_tokens"] == 10
    assert usage[1]["cache_hit"]
    assert "api_key" not in json.dumps(usage).lower()


def test_public_release_record_has_only_allowed_fields() -> None:
    row = {
        "question": "What should the team submit?",
        "type": "direct_lookup",
        "gold_chunk_ids": ["2025_v1.1:A1.1.1"],
        "gold_rule_ids": ["A1.1.1"],
        "gold_answer": "The system form.",
        "partition": "train",
        "corpus_version": "2025_v1.1",
        "generator_model": "gemini-2.5-flash",
    }

    assert _release_record(row) == {
        "question": "What should the team submit?",
        "type": "direct_lookup",
        "gold_rule_ids": ["A1.1.1"],
        "corpus_version": "2025_v1.1",
    }


class DryRunAdapter:
    def complete(self, prompt: str, model: str, max_output_tokens: int) -> LLMResult:
        if "exactly two objects" in prompt:
            result = {
                "direct_lookup": {
                    "question": "How should our team prepare the solar panel schedule?",
                    "short_gold_answer": "The approved plan is recorded before inspection.",
                },
                "compliance_style": {
                    "question": "What should we check before presenting the solar panel plan?",
                    "short_gold_answer": "The approved plan is recorded before inspection.",
                },
            }
        else:
            result = {
                "answerable_from_gold": True,
                "answer_faithful": True,
                "natural_team_question": True,
                "reason": "The fixture supports the answer.",
            }
        return LLMResult(json.dumps(result), model, 10, 8, 0.0001)


def test_dry_run_uses_five_chunks_and_validates_two_questions_each(tmp_path) -> None:
    client = CachedLLM(
        provider="gemini",
        model="fake-model",
        max_calls=15,
        adapter=DryRunAdapter(),
        cache_dir=tmp_path / "cache",
        usage_log=tmp_path / "usage.jsonl",
        interval_seconds=0,
    )
    chunks = [
        {
            "chunk_id": f"fixture:{index}",
            "rule_id": f"T3.2.{index + 1}",
            "corpus_version": "2025_v1.1",
            "section_path": ["T TECHNICAL", "T3 Chassis"],
            "text": "The team records the approved plan before inspection.",
            "token_count": 9,
            "is_heading_like": False,
        }
        for index in range(5)
    ]

    result = run_dry_run(client, chunks, dry_run=False)

    assert result["sampled_chunks"] == 5
    assert result["api_calls_this_run"] == 15
    assert result["questions"]["direct_lookup"]["accepted"] == 5
    assert result["questions"]["compliance_style"]["accepted"] == 5


def test_target_plan_is_capped_to_expected_partition_totals() -> None:
    plan = target_call_plan()

    assert plan["total_questions"] == 2600
    assert plan["single_answerable"] == 1820
    assert plan["multi_rule"] == 390
    assert plan["unanswerable"] == 390
    assert plan["uncached_calls"] == 4290


def test_baseline_reports_unanswerable_scores_and_multirule_coverage() -> None:
    class FakeRetriever:
        def rank_many(self, queries, k, candidate_pool):
            results = [
                [
                    {"rule_id": "T3.2.1", "chunk_id": "chunk-a", "score": 0.81},
                    {"rule_id": "T3.2.2", "chunk_id": "chunk-b", "score": 0.77},
                ]
                for _ in queries
            ]
            return {method: results for method in ("dense", "bm25", "fused")}

    rows = [
        {
            "question": "Which topic is specified?",
            "type": "unanswerable",
            "gold_rule_ids": [],
            "gold_chunk_ids": [],
            "corpus_version": "2025_v1.1",
        },
        {
            "question": "How do the sibling requirements work together?",
            "type": "multi_rule",
            "gold_rule_ids": ["T3.2.1", "T3.2.2"],
            "gold_chunk_ids": ["chunk-a", "chunk-b"],
            "corpus_version": "2025_v1.1",
        },
    ]

    result = evaluate_partition(
        rows,
        partition="fixture",
        embedding_text="plain",
        retriever_factory=lambda *args, **kwargs: FakeRetriever(),
    )

    unanswerable = next(row for row in result if row["type"] == "unanswerable")
    multi_rule = next(row for row in result if row["type"] == "multi_rule")
    assert unanswerable["recall@10"] is None
    assert "median=0.8100" in unanswerable["top1_score_distribution"]
    assert multi_rule["full_coverage@10"] == 1.0
