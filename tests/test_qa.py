"""Small offline fixtures for QA policy, adapters, and public-release shape."""

import json
import os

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
from qa.llm import (
    CachedLLM,
    CallBudget,
    CallBudgetExceeded,
    DailyBudgetReached,
    LLMCallError,
    LLMResult,
    _permission_hint,
    available_model_names,
    load_environment,
    selected_model,
)
from qa.splits import family_partition, temporal_rule_tags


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


def test_daily_call_cap_persists_across_client_resumes(tmp_path) -> None:
    state = tmp_path / "daily.json"
    first = CallBudget(max_calls=10, daily_cap=1, state_path=state)
    first.consume()
    with pytest.raises(DailyBudgetReached):
        first.consume()

    resumed = CallBudget(max_calls=10, daily_cap=1, state_path=state)
    with pytest.raises(DailyBudgetReached):
        resumed.consume()


def test_dotenv_loading_preserves_real_environment_precedence(tmp_path, monkeypatch) -> None:
    api_setting = "LLM" + "_API" + "_KEY"
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(f"{api_setting}=from-dotenv\nDOTENV_ONLY=value\n", encoding="utf-8")
    monkeypatch.setenv(api_setting, "from-process")
    monkeypatch.delenv("DOTENV_ONLY", raising=False)

    load_environment(dotenv_file)

    assert os.environ[api_setting] == "from-process"
    assert os.environ["DOTENV_ONLY"] == "value"


def test_provider_error_redacts_configured_value_from_message_and_details(
    monkeypatch, tmp_path
) -> None:
    credential_value = "value-to-redact"
    monkeypatch.setenv("LLM" + "_API" + "_KEY", credential_value)

    class RaisingAdapter:
        def complete(self, prompt: str, model: str, max_output_tokens: int) -> LLMResult:
            raise RuntimeError(f"provider rejected credential {credential_value}")

    client = CachedLLM(
        provider="gemini",
        model="fake-model",
        max_calls=1,
        adapter=RaisingAdapter(),
        cache_dir=tmp_path / "cache",
        usage_log=tmp_path / "usage.jsonl",
        interval_seconds=0,
    )

    with pytest.raises(LLMCallError) as caught:
        client.complete("fixture prompt")

    assert caught.value.original_type == "RuntimeError"
    assert "provider rejected credential [REDACTED]" == caught.value.original_message
    assert credential_value not in str(caught.value)
    assert credential_value not in caught.value.original_message
    usage_path = tmp_path / "usage.jsonl"
    assert not usage_path.exists() or credential_value not in usage_path.read_text(encoding="utf-8")


def test_model_unavailable_error_suggests_model_override_not_network_permission() -> None:
    error = LLMCallError(
        "gemini request failed (HTTP 404: model no longer available)",
        original_type="ClientError",
        original_message="404 model no longer available",
    )

    assert "set LLM_MODEL" in _permission_hint(error)
    assert "gemini-3.5-flash-lite" in _permission_hint(error)
    assert "no network permission issue" in _permission_hint(error)


def test_selected_model_requires_explicit_environment_value(monkeypatch) -> None:
    monkeypatch.delenv("LLM_MODEL", raising=False)
    with pytest.raises(ValueError, match="LLM_MODEL is required"):
        selected_model("gemini")

    monkeypatch.setenv("LLM_MODEL", "models/gemini-fixture")
    assert selected_model("gemini") == "models/gemini-fixture"


def test_model_listing_returns_text_model_names_only() -> None:
    class GeminiModels:
        def list(self):
            return [
                type(
                    "Model",
                    (),
                    {"name": "models/text-model", "supported_actions": ["generateContent"]},
                )(),
                type(
                    "Model",
                    (),
                    {"name": "models/embed-model", "supported_actions": ["embedContent"]},
                )(),
            ]

    gemini = type("Adapter", (), {"client": type("Client", (), {"models": GeminiModels()})()})()

    assert available_model_names("gemini", gemini) == ["models/text-model"]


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
        elif "one natural question" in prompt:
            result = {
                "question": "How can our crew coordinate inspection timing with electrical paperwork?",
                "short_gold_answer": "The team records the approved plan before inspection.",
            }
        elif "Write one plausible, concise question" in prompt:
            result = {"question": "Where may our team store the event trailer overnight?"}
        else:
            candidates = json.loads(prompt.split("Candidates:\n", maxsplit=1)[1])
            verdict = (
                {
                    "none_of_chunks_answer": True,
                    "natural_team_question": True,
                    "reason": "No retrieved chunk answers it.",
                }
                if "none_of_chunks_answer" in prompt
                else {
                    "answerable_from_gold": True,
                    "answer_faithful": True,
                    "natural_team_question": True,
                    "reason": "The fixture supports the answer.",
                }
            )
            result = {
                "validations": [
                    {"candidate_id": row["candidate_id"], **verdict} for row in candidates
                ]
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
    assert result["api_calls_this_run"] == 10
    assert result["questions"]["direct_lookup"]["accepted"] == 5
    assert result["questions"]["compliance_style"]["accepted"] == 5
    assert result["questions"]["multi_rule"]["accepted"] == 1
    assert result["questions"]["unanswerable"]["accepted"] == 1


def test_target_plan_is_capped_to_expected_partition_totals() -> None:
    plan = target_call_plan()

    assert plan["total_questions"] == 2600
    assert plan["single_answerable"] == 1820
    assert plan["multi_rule"] == 390
    assert plan["unanswerable"] == 390
    assert plan["generation_calls"] == 1690
    assert plan["validation_calls"] == 260
    assert plan["uncached_calls"] == 1950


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
            "temporal_tag": "new",
        },
        {
            "question": "How do the sibling requirements work together?",
            "type": "multi_rule",
            "gold_rule_ids": ["T3.2.1", "T3.2.2"],
            "gold_chunk_ids": ["chunk-a", "chunk-b"],
            "corpus_version": "2025_v1.1",
            "temporal_tag": "changed",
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


def test_temporal_tags_compare_normalized_rule_text() -> None:
    prior = [
        {"rule_id": "T3.2.1", "text": "Old wording continues."},
        {"rule_id": "T3.2.2", "text": "Same wording."},
    ]
    current = [
        {"rule_id": "T3.2.1", "text": "New wording continues."},
        {"rule_id": "T3.2.2", "text": "Same   wording."},
        {"rule_id": "T3.2.3", "text": "Brand new rule."},
    ]

    assert temporal_rule_tags({"T3.2.1", "T3.2.2", "T3.2.3"}, prior, current) == {
        "T3.2.1": "changed",
        "T3.2.2": "unchanged_text",
        "T3.2.3": "new",
    }


def test_split_report_lists_family_concentration_and_unmatched_guesses(tmp_path) -> None:
    from qa.splits import build_split_report

    family = next(
        f"T{number}.2" for number in range(1, 100) if family_partition(f"T{number}.2") == "train"
    )
    chunks_2025 = [
        {
            "rule_id": f"{family}.{number}",
            "chunk_id": f"2025_v1.1:{family}.{number}",
            "text": f"Rule text {number} differs.",
            "token_count": 10,
            "is_heading_like": False,
        }
        for number in range(1, 5)
    ]
    chunks_2026 = [dict(row, corpus_version="2026_v1.1") for row in chunks_2025]
    report = tmp_path / "split.md"
    build_split_report(
        {"2025_v1.1": chunks_2025, "2026_v1.1": chunks_2026},
        set(),
        {
            "unique_changelog_rule_ids": 1,
            "matched_current_rule_ids": 0,
            "unmatched_changelog_rule_ids": 1,
            "match_rate": 0.0,
            "unmatched_examples": ["T14.7"],
            "unmatched_descriptions": {"T14.7": ["Removed redundant rule"]},
        },
        report,
    )
    content = report.read_text(encoding="utf-8")

    assert "Five largest families per partition" in content
    assert "YES" in content
    assert "T14.7" in content
    assert "Removed redundant rule" in content
