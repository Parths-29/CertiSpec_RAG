"""Generate and validate resumable synthetic QA partitions from local rule chunks."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"
QA_DIR = ROOT / "data" / "qa"
PROMPT_DIR = ROOT / "qa" / "prompts"
DATA_CARD = ROOT / "docs" / "DATA_CARD_QA.md"
SOURCE_VERSION = "2025_v1.1"
TEMPORAL_VERSION = "2026_v1.1"
TARGETS = {
    "train": 1500,
    "calibration": 300,
    "test_iid": 300,
    "shift_section": 300,
    "shift_temporal": 200,
}
UNANSWERABLE_TYPE = "unanswerable"
ANSWERABLE_TYPES = ("direct_lookup", "compliance_style", "multi_rule")
RULE_ID_RE = re.compile(r"\b(?:DC|CV|EV|IN|A|T|S|D)\s*\d+(?:\.\d+)*\b", re.IGNORECASE)
WORD_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
STOP_WORDS = {
    "a",
    "about",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "been",
    "being",
    "but",
    "by",
    "can",
    "could",
    "do",
    "does",
    "for",
    "from",
    "has",
    "have",
    "how",
    "i",
    "if",
    "in",
    "is",
    "it",
    "its",
    "may",
    "my",
    "of",
    "on",
    "or",
    "our",
    "should",
    "that",
    "the",
    "their",
    "them",
    "there",
    "these",
    "this",
    "those",
    "to",
    "under",
    "what",
    "when",
    "which",
    "who",
    "will",
    "with",
    "would",
    "you",
    "your",
}
MAX_LEXICAL_OVERLAP = 0.50
DEFAULT_NEAR_DUPLICATE_THRESHOLD = 0.92


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    temporary.replace(path)


def prompt_template(name: str, **values: str) -> str:
    prompt = (PROMPT_DIR / name).read_text(encoding="utf-8")
    for key, value in values.items():
        prompt = prompt.replace(f"<<{key}>>", value)
    return prompt


def parse_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    value = json.loads(cleaned)
    if not isinstance(value, dict):
        raise TypeError("LLM result must be a JSON object")
    return value


def lexical_overlap(question: str, gold_texts: list[str]) -> float:
    question_words = {word.lower() for word in WORD_RE.findall(question)} - STOP_WORDS
    gold_words = {
        word.lower() for text in gold_texts for word in WORD_RE.findall(text)
    } - STOP_WORDS
    if not question_words or not gold_words:
        return 0.0
    return len(question_words & gold_words) / len(question_words | gold_words)


def quality_reasons(question: str, gold_texts: list[str]) -> list[str]:
    reasons: list[str] = []
    if not question.strip():
        reasons.append("empty_question")
    if RULE_ID_RE.search(question):
        reasons.append("question_contains_rule_id")
    question_words = [word.lower() for word in WORD_RE.findall(question)]
    for text in gold_texts:
        gold_words = [word.lower() for word in WORD_RE.findall(text)]
        question_ngrams = {
            tuple(question_words[index : index + 6])
            for index in range(max(0, len(question_words) - 5))
        }
        if any(
            tuple(gold_words[index : index + 6]) in question_ngrams
            for index in range(max(0, len(gold_words) - 5))
        ):
            reasons.append("copies_six_word_span")
            break
    if gold_texts and lexical_overlap(question, gold_texts) >= MAX_LEXICAL_OVERLAP:
        reasons.append("lexical_overlap_over_threshold")
    return reasons


class SemanticDeduplicator:
    """Cosine-similarity deduplication with an injectable encoder for unit tests."""

    def __init__(
        self,
        threshold: float = DEFAULT_NEAR_DUPLICATE_THRESHOLD,
        encoder: Callable[[list[str]], Any] | None = None,
    ) -> None:
        self.threshold = threshold
        self.encoder = encoder
        self.texts: list[str] = []
        self.vectors: Any = None

    def _encode(self, texts: list[str]) -> Any:
        import numpy as np

        if self.encoder is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer("BAAI/bge-small-en-v1.5")
            self.encoder = lambda values: model.encode(
                values,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        return np.asarray(self.encoder(texts), dtype="float32")

    def add_existing(self, texts: list[str]) -> None:
        if not texts:
            return
        vectors = self._encode(texts)
        if self.vectors is None:
            self.vectors = vectors
        else:
            import numpy as np

            self.vectors = np.concatenate([self.vectors, vectors], axis=0)
        self.texts.extend(texts)

    def accept(self, text: str) -> bool:
        vector = self._encode([text])
        if self.vectors is not None:
            similarities = vector @ self.vectors.T
            if float(similarities.max()) >= self.threshold:
                return False
        if self.vectors is None:
            self.vectors = vector
        else:
            import numpy as np

            self.vectors = np.concatenate([self.vectors, vector], axis=0)
        self.texts.append(text)
        return True


def _eligible(chunk: dict[str, Any]) -> bool:
    return not bool(chunk.get("is_heading_like", int(chunk.get("token_count", 0)) < 10))


def _chunk_text(chunk: dict[str, Any]) -> str:
    return str(chunk.get("text", ""))


def _group_chunks(chunks: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    from qa.splits import rule_family

    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for chunk in chunks:
        if _eligible(chunk):
            groups[rule_family(str(chunk["rule_id"]))].append(chunk)
    for siblings in groups.values():
        siblings.sort(key=lambda chunk: (str(chunk["rule_id"]), str(chunk["chunk_id"])))
    return groups


def _qa_record(
    *,
    question: str,
    question_type: str,
    chunks: list[dict[str, Any]],
    corpus_version: str,
    partition: str,
    model: str,
    answer: str | None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "question": question.strip(),
        "type": question_type,
        "gold_chunk_ids": [str(chunk["chunk_id"]) for chunk in chunks],
        "gold_rule_ids": sorted({str(chunk["rule_id"]) for chunk in chunks}),
        "partition": partition,
        "corpus_version": corpus_version,
        "generator_model": model,
    }
    if answer is not None:
        record["gold_answer"] = answer.strip()
    return record


def _release_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "question": record["question"],
        "type": record["type"],
        "gold_rule_ids": record["gold_rule_ids"],
        "corpus_version": record["corpus_version"],
    }


def _load_prompts_and_chunks(version: str, data_dir: Path) -> list[dict[str, Any]]:
    return read_jsonl(data_dir / f"chunks_{version}.jsonl")


def _render_gold_chunks(chunks: list[dict[str, Any]]) -> str:
    compact = [
        {
            "chunk_id": chunk["chunk_id"],
            "rule_id": chunk["rule_id"],
            "text": chunk["text"],
        }
        for chunk in chunks
    ]
    return json.dumps(compact, ensure_ascii=False, indent=2)


def _call(client: Any, prompt: str, label: str, dry_run: bool, max_output_tokens: int) -> str:
    if dry_run:
        print(f"\n===== PROMPT: {label} =====\n{prompt}")
    result = client.complete(prompt, max_output_tokens=max_output_tokens)
    if dry_run:
        print(f"\n===== RESULT: {label} =====\n{result.text}")
    return result.text


def _validate_answerable(
    client: Any,
    question: str,
    answer: str,
    chunks: list[dict[str, Any]],
    dry_run: bool,
) -> tuple[bool, str]:
    prompt = prompt_template(
        "validate_answerable.md",
        QUESTION=question,
        GOLD_ANSWER=answer,
        GOLD_CHUNKS_JSON=_render_gold_chunks(chunks),
    )
    try:
        result = parse_json(_call(client, prompt, "answerable validation", dry_run, 250))
    except (json.JSONDecodeError, TypeError):
        return False, "invalid_validator_json"
    valid = all(
        result.get(field) is True
        for field in ("answerable_from_gold", "answer_faithful", "natural_team_question")
    )
    return valid, str(result.get("reason", ""))


def _record_rejection(
    rejections: list[dict[str, Any]],
    partition: str,
    question_type: str,
    reason: str,
) -> None:
    rejections.append(
        {
            "partition": partition,
            "type": question_type,
            "reason": reason,
        }
    )


def _run_cost_usd(client: Any) -> float | None:
    billed_rows = [row for row in client.usage if not row["cache_hit"]]
    if any(row.get("estimated_cost_usd") is None for row in billed_rows):
        return None
    return sum(float(row.get("estimated_cost_usd") or 0.0) for row in billed_rows)


def write_data_card(
    *,
    provider: str,
    model: str,
    generated_at: str,
    stats: dict[str, Any],
    complete: bool,
) -> None:
    cost = stats.get("total_usage_cost_usd")
    cost_text = "unavailable for this provider/model" if cost is None else f"${float(cost):.6f} USD"
    rejection_lines = [
        "| Partition | Type | Candidates | Accepted | Rejected | Rejection rate |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for partition, type_stats in sorted(stats.get("by_partition_type", {}).items()):
        for question_type, values in sorted(type_stats.items()):
            candidates = values.get("candidates", 0)
            rejected = values.get("rejected", 0)
            rate = rejected / candidates if candidates else 0.0
            rejection_lines.append(
                f"| {partition} | {question_type} | {candidates} | {values.get('accepted', 0)} | {rejected} | {rate:.2%} |"
            )
    rejection_reasons = [
        "| Type | Rejection reason | Count |",
        "|---|---|---:|",
    ]
    for question_type, reasons in sorted(stats.get("rejection_reasons", {}).items()):
        for reason, count in sorted(reasons.items()):
            rejection_reasons.append(f"| {question_type} | {reason} | {count} |")
    lines = [
        "# Synthetic QA data card",
        "",
        f"Status: {'complete' if complete else 'partial or dry-run only'}.",
        "",
        "## Provenance",
        "",
        "Questions are generated from locally rebuilt rule chunks. Train, calibration, test_iid, and shift_section use FS Rules 2025 v1.1; shift_temporal uses FS Rules 2026 v1.1. Chunk text and PDFs stay local and gitignored. The public-release JSONL contains question, type, gold rule IDs, and corpus version only.",
        "",
        "## Model, prompts, and generation date",
        "",
        f"- Provider: `{provider}`",
        f"- Model: `{model}`",
        f"- Generation date (UTC): `{generated_at}`",
        "- Prompt templates: `qa/prompts/chunk_questions.md`, `multi_rule.md`, `unanswerable.md`, `validate_answerable.md`, and `validate_unanswerable.md`.",
        "- Every provider response is cached locally by model and prompt SHA-256; cache and usage log are gitignored.",
        f"- API usage: {stats.get('api_calls_this_run', 0)} uncached requests, {stats.get('prompt_tokens_this_run', 0)} input tokens, {stats.get('completion_tokens_this_run', 0)} output tokens.",
        f"- Token-derived metered-cost estimate: {cost_text}; this is a usage-based estimate, not an account invoice.",
        "",
        "## Rejection statistics",
        "",
        *rejection_lines,
        "",
        "### Rejection reasons",
        "",
        *rejection_reasons,
        "",
        "Question text is rejected if it contains a rule-ID pattern, repeats a six-word span from a gold chunk, or reaches the configured lexical Jaccard overlap threshold (0.50). Semantic near duplicates at cosine similarity 0.92 or above are removed across all partitions. Answerable rows also require the validator to confirm answerability from only the gold chunk(s), answer faithfulness, and natural team-member phrasing. Unanswerable rows are validated against the top 10 fused retrieval chunks for their source corpus.",
        "",
        "## Known limitations",
        "",
        "Synthetic questions may reflect model phrasing and may omit the variety of real team-member language. Rule IDs and changelog matches are exact strings; moved or renumbered rules can be missed. The generated partitions are not a substitute for expert review. No baseline retrieval outcome is used to filter answerable questions.",
        "",
        "## Copyright",
        "",
        "FSG's rules website states: ‘All documents, rules, and materials hosted on this website are protected by copyright law.’ It also prohibits reuse or redistribution without express written permission. PDFs and chunk text are not redistributed; release rows contain questions, rule IDs, and corpus version only. See `docs/DATA_POLICY.md`.",
        "",
    ]
    DATA_CARD.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def _generate_unanswerable(
    client: Any,
    question_index: int,
    corpus_version: str,
    retriever: Any,
    deduplicator: SemanticDeduplicator,
    dry_run: bool,
) -> tuple[dict[str, Any] | None, str]:
    from retrieval.hybrid import read_chunks

    context = read_chunks(corpus_version)
    context_text = "\n".join(
        f"{row['section_path']}: {row['text']}" for row in context[:80] if _eligible(row)
    )
    prompt = prompt_template(
        "unanswerable.md",
        CONTEXT_TEXT=context_text,
        CANDIDATE_INDEX=str(question_index),
    )
    try:
        generated = parse_json(_call(client, prompt, "unanswerable generation", dry_run, 250))
    except (json.JSONDecodeError, TypeError):
        return None, "invalid_generation_json"
    question = str(generated.get("question", "")).strip()
    reasons = quality_reasons(question, [])
    if reasons:
        return None, ",".join(reasons)
    retrieved = retriever.search(question, k=10)
    prompt = prompt_template(
        "validate_unanswerable.md",
        QUESTION=question,
        RETRIEVED_CHUNKS_JSON=_render_gold_chunks(retrieved),
    )
    try:
        validation = parse_json(_call(client, prompt, "unanswerable validation", dry_run, 250))
    except (json.JSONDecodeError, TypeError):
        return None, "invalid_validator_json"
    if validation.get("none_of_chunks_answer") is not True:
        return None, f"validator_found_answer:{validation.get('reason', '')}".strip(":")
    if validation.get("natural_team_question") is not True:
        return None, "unnatural_question"
    if not deduplicator.accept(question):
        return None, "near_duplicate"
    return (
        {
            "question": question,
            "type": UNANSWERABLE_TYPE,
            "gold_chunk_ids": [],
            "gold_rule_ids": [],
            "partition": "",
            "corpus_version": corpus_version,
            "generator_model": client.model,
        },
        "",
    )


def _persist_partition(
    partition: str, records: list[dict[str, Any]], qa_dir: Path = QA_DIR
) -> None:
    internal_path = qa_dir / f"{partition}.jsonl"
    release_path = qa_dir / "release" / f"{partition}.jsonl"
    write_jsonl_atomic(internal_path, records)
    write_jsonl_atomic(release_path, [_release_record(row) for row in records])


def _load_prior_data(
    deduplicator: SemanticDeduplicator, qa_dir: Path = QA_DIR
) -> dict[str, list[dict[str, Any]]]:
    records_by_partition = {
        partition: read_jsonl(qa_dir / f"{partition}.jsonl") for partition in TARGETS
    }
    deduplicator.add_existing(
        [str(row["question"]) for rows in records_by_partition.values() for row in rows]
    )
    return records_by_partition


def run_dry_run(
    client: Any,
    chunks: list[dict[str, Any]],
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    sample = [chunk for chunk in chunks if _eligible(chunk)][:5]
    if len(sample) < 5:
        raise ValueError("Dry-run needs five eligible chunks in the source corpus.")
    summary: dict[str, Counter[str]] = defaultdict(Counter)
    rejection_reasons: Counter[tuple[str, str]] = Counter()
    for chunk in sample:
        prompt = prompt_template(
            "chunk_questions.md",
            RULE_ID=str(chunk["rule_id"]),
            SECTION_PATH=" > ".join(map(str, chunk.get("section_path", []))),
            CHUNK_TEXT=_chunk_text(chunk),
        )
        generated = parse_json(
            _call(client, prompt, "direct and compliance generation", dry_run, 900)
        )
        for question_type, key in (
            ("direct_lookup", "direct_lookup"),
            ("compliance_style", "compliance_style"),
        ):
            summary[question_type]["candidates"] += 1
            item = generated.get(key, {})
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("question"), str)
                or not isinstance(item.get("short_gold_answer"), str)
            ):
                summary[question_type]["rejected"] += 1
                summary[question_type]["generation_rejected"] += 1
                rejection_reasons[(question_type, "invalid_generation_shape")] += 1
                continue
            question = str(item["question"])
            answer = str(item["short_gold_answer"])
            if quality_reasons(question, [_chunk_text(chunk)]):
                reasons = quality_reasons(question, [_chunk_text(chunk)])
                summary[question_type]["rejected"] += 1
                summary[question_type]["quality_rejected"] += 1
                for reason in reasons:
                    rejection_reasons[(question_type, reason)] += 1
                continue
            valid, reason = _validate_answerable(client, question, answer, [chunk], dry_run)
            if valid:
                summary[question_type]["accepted"] += 1
            else:
                summary[question_type]["rejected"] += 1
                summary[question_type]["validation_rejected"] += 1
                rejection_reasons[(question_type, f"validation:{reason}")] += 1
    return {
        "sampled_chunks": len(sample),
        "api_calls_this_run": client.calls_this_run,
        "questions": {key: dict(value) for key, value in summary.items()},
        "prompt_tokens_this_run": sum(int(row["prompt_tokens"]) for row in client.usage),
        "completion_tokens_this_run": sum(int(row["completion_tokens"]) for row in client.usage),
        "total_usage_cost_usd": _run_cost_usd(client),
        "rejection_reasons": {
            question_type: {
                reason: count
                for (key_type, reason), count in rejection_reasons.items()
                if key_type == question_type
            }
            for question_type in {key_type for key_type, _ in rejection_reasons}
        },
    }


def target_call_plan(targets: dict[str, int] = TARGETS) -> dict[str, int]:
    questions = Counter()
    calls = 0
    for target in targets.values():
        single = round(target * 0.70)
        if single % 2:
            single -= 1
        multi = round(target * 0.15)
        unanswerable = target - single - multi
        questions.update(
            {
                "single_answerable": single,
                "multi_rule": multi,
                "unanswerable": unanswerable,
            }
        )
        calls += single // 2 + single + 2 * multi + 2 * unanswerable
    return {
        **questions,
        "total_questions": sum(targets.values()),
        "uncached_calls": calls,
    }


def run_generation(
    client: Any,
    *,
    targets: dict[str, int] = TARGETS,
    data_dir: Path = DATA_DIR,
    qa_dir: Path = QA_DIR,
    dry_run: bool = False,
    deduplicator: SemanticDeduplicator | None = None,
    max_candidates: int | None = None,
) -> dict[str, Any]:
    from qa.splits import build_rule_assignments, load_split_data

    chunks_by_version, temporal_rule_ids, _ = load_split_data(data_dir)
    all_rule_ids = {
        str(chunk["rule_id"]) for corpus in chunks_by_version.values() for chunk in corpus
    }
    assignments = build_rule_assignments(all_rule_ids)
    candidates_by_partition: dict[str, list[dict[str, Any]]] = {key: [] for key in targets}
    for chunk in chunks_by_version[SOURCE_VERSION]:
        rule_id = str(chunk["rule_id"])
        if _eligible(chunk) and rule_id not in temporal_rule_ids:
            partition = assignments[rule_id]
            candidates_by_partition[partition].append(chunk)
    for chunk in chunks_by_version[TEMPORAL_VERSION]:
        if _eligible(chunk) and str(chunk["rule_id"]) in temporal_rule_ids:
            candidates_by_partition["shift_temporal"].append(chunk)

    for partition, chunks in candidates_by_partition.items():
        chunks.sort(key=lambda chunk: str(chunk["chunk_id"]))
    if deduplicator is None:
        deduplicator = SemanticDeduplicator()
    prior = (
        _load_prior_data(deduplicator, qa_dir)
        if set(targets) == set(TARGETS)
        else {partition: read_jsonl(qa_dir / f"{partition}.jsonl") for partition in targets}
    )
    candidate_checks: Counter[tuple[str, str]] = Counter()
    rejection_path = qa_dir / "rejections.jsonl"
    rejections = read_jsonl(rejection_path)

    def reject(partition: str, question_type: str, reason: str) -> None:
        _record_rejection(rejections, partition, question_type, reason)
        write_jsonl_atomic(rejection_path, rejections)

    retrievers: dict[str, Any] = {}

    def accept_candidate(
        partition: str,
        question_type: str,
        question: str,
        answer: str,
        gold_chunks: list[dict[str, Any]],
        corpus_version: str,
    ) -> None:
        candidate_checks[(partition, question_type)] += 1
        quality = quality_reasons(question, [_chunk_text(chunk) for chunk in gold_chunks])
        if quality:
            reject(partition, question_type, ",".join(quality))
            return
        valid, reason = _validate_answerable(client, question, answer, gold_chunks, dry_run)
        if not valid:
            reject(partition, question_type, f"validation:{reason}")
            return
        if not deduplicator.accept(question):
            reject(partition, question_type, "near_duplicate")
            return
        record = _qa_record(
            question=question,
            question_type=question_type,
            chunks=gold_chunks,
            corpus_version=corpus_version,
            partition=partition,
            model=client.model,
            answer=answer,
        )
        prior[partition].append(record)
        _persist_partition(partition, prior[partition], qa_dir)

    for partition, target in targets.items():
        existing_counts = Counter(str(row["type"]) for row in prior[partition])
        single_target = round(target * 0.70)
        if single_target % 2:
            single_target -= 1
        multi_target = round(target * 0.15)
        unanswerable_target = target - single_target - multi_target
        singles_need = {
            "direct_lookup": max(single_target // 2 - existing_counts["direct_lookup"], 0),
            "compliance_style": max(single_target // 2 - existing_counts["compliance_style"], 0),
        }
        chunks = candidates_by_partition[partition]
        chunks.sort(key=lambda chunk: hashlib.sha256(str(chunk["chunk_id"]).encode()).hexdigest())
        for chunk in chunks:
            if not any(singles_need.values()):
                break
            prior_types = {
                str(row["type"])
                for row in prior[partition]
                if row["gold_chunk_ids"] == [str(chunk["chunk_id"])]
            }
            if all(question_type in prior_types for question_type in singles_need):
                continue
            prompt = prompt_template(
                "chunk_questions.md",
                RULE_ID=str(chunk["rule_id"]),
                SECTION_PATH=" > ".join(map(str, chunk.get("section_path", []))),
                CHUNK_TEXT=_chunk_text(chunk),
            )
            try:
                generated = parse_json(
                    _call(client, prompt, f"{partition} single questions", dry_run, 900)
                )
            except (json.JSONDecodeError, TypeError):
                for question_type, needed in singles_need.items():
                    if needed > 0:
                        candidate_checks[(partition, question_type)] += 1
                        reject(partition, question_type, "invalid_generation_json")
                continue
            for question_type in ("direct_lookup", "compliance_style"):
                if singles_need[question_type] <= 0 or question_type in prior_types:
                    continue
                candidate = generated.get(question_type, {})
                if not isinstance(candidate, dict):
                    candidate = {}
                accept_candidate(
                    partition,
                    question_type,
                    str(candidate.get("question", "")),
                    str(candidate.get("short_gold_answer", "")),
                    [chunk],
                    SOURCE_VERSION,
                )
                singles_need[question_type] = max(
                    single_target // 2
                    - sum(1 for row in prior[partition] if row["type"] == question_type),
                    0,
                )
            if max_candidates is not None and sum(candidate_checks.values()) >= max_candidates:
                break

        sibling_groups = _group_chunks(chunks)
        pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for siblings in sibling_groups.values():
            rule_seen: set[str] = set()
            pair: list[dict[str, Any]] = []
            for sibling in siblings:
                rule_id = str(sibling["rule_id"])
                if rule_id in rule_seen:
                    continue
                rule_seen.add(rule_id)
                pair.append(sibling)
                if len(pair) == 2:
                    pairs.append((pair[0], pair[1]))
                    pair = []
        pairs.sort(key=lambda pair: (str(pair[0]["chunk_id"]), str(pair[1]["chunk_id"])))
        multi_need = max(multi_target - existing_counts["multi_rule"], 0)
        for left, right in pairs:
            if multi_need <= 0:
                break
            prompt = prompt_template(
                "multi_rule.md",
                SOURCES_JSON=_render_gold_chunks([left, right]),
            )
            try:
                generated = parse_json(
                    _call(client, prompt, f"{partition} multi-rule", dry_run, 500)
                )
            except (json.JSONDecodeError, TypeError):
                candidate_checks[(partition, "multi_rule")] += 1
                reject(partition, "multi_rule", "invalid_generation_json")
                continue
            if not isinstance(generated.get("question"), str) or not isinstance(
                generated.get("short_gold_answer"), str
            ):
                candidate_checks[(partition, "multi_rule")] += 1
                reject(partition, "multi_rule", "invalid_generation_shape")
                continue
            accept_candidate(
                partition,
                "multi_rule",
                str(generated.get("question", "")),
                str(generated.get("short_gold_answer", "")),
                [left, right],
                SOURCE_VERSION,
            )
            multi_need = max(
                multi_target - sum(1 for row in prior[partition] if row["type"] == "multi_rule"), 0
            )
            if max_candidates is not None and sum(candidate_checks.values()) >= max_candidates:
                break

        unanswerable_need = max(unanswerable_target - existing_counts[UNANSWERABLE_TYPE], 0)
        source_version = TEMPORAL_VERSION if partition == "shift_temporal" else SOURCE_VERSION
        if unanswerable_need > 0:
            if source_version not in retrievers:
                from retrieval.hybrid import HybridRetriever

                retrievers[source_version] = HybridRetriever.from_version(source_version)
            attempt = 0
            while unanswerable_need > 0:
                candidate_checks[(partition, UNANSWERABLE_TYPE)] += 1
                question_record, failure = _generate_unanswerable(
                    client,
                    attempt,
                    source_version,
                    retrievers[source_version],
                    deduplicator,
                    dry_run,
                )
                attempt += 1
                if question_record is None:
                    reject(partition, UNANSWERABLE_TYPE, failure)
                else:
                    question_record["partition"] = partition
                    prior[partition].append(question_record)
                    _persist_partition(partition, prior[partition], qa_dir)
                    unanswerable_need = max(
                        unanswerable_target
                        - sum(1 for row in prior[partition] if row["type"] == UNANSWERABLE_TYPE),
                        0,
                    )
                if max_candidates is not None and sum(candidate_checks.values()) >= max_candidates:
                    break
                if attempt >= max(10, unanswerable_target * 10):
                    break

        if dry_run:
            break

    by_partition_type: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
    rejection_counts: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    rejection_reasons: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rejections:
        rejection_counts[(str(row["partition"]), str(row["type"]))]["rejected"] += 1
        rejection_reasons[str(row["type"])][str(row["reason"])] += 1
    for partition, rows in prior.items():
        all_types = {str(row["type"]) for row in rows} | {
            question_type
            for rejected_partition, question_type in rejection_counts
            if rejected_partition == partition
        }
        for question_type in all_types:
            accepted = sum(str(row["type"]) == question_type for row in rows)
            rejected = rejection_counts[(partition, question_type)]["rejected"]
            by_partition_type[partition][question_type] = {
                "candidates": accepted + rejected,
                "accepted": accepted,
                "rejected": rejected,
            }
    result = {
        "by_partition_type": by_partition_type,
        "accepted": dict(Counter(str(row["type"]) for rows in prior.values() for row in rows)),
        "rejections": len(rejections),
        "api_calls_this_run": client.calls_this_run,
        "prompt_tokens_this_run": sum(int(row["prompt_tokens"]) for row in client.usage),
        "completion_tokens_this_run": sum(int(row["completion_tokens"]) for row in client.usage),
        "total_usage_cost_usd": _run_cost_usd(client),
        "rejection_reasons": {
            question_type: dict(reasons) for question_type, reasons in rejection_reasons.items()
        },
    }
    if not dry_run:
        rejection_reason_counts: dict[str, Counter[str]] = defaultdict(Counter)
        for row in rejections:
            rejection_reason_counts[str(row["type"])][str(row["reason"])] += 1
        write_data_card(
            provider=client.provider,
            model=client.model,
            generated_at=datetime.now(UTC).date().isoformat(),
            stats=result,
            rejection_reasons={
                question_type: dict(reasons)
                for question_type, reasons in rejection_reason_counts.items()
            },
            complete=all(
                sum(str(row["type"]) == question_type for row in prior[partition]) >= target
                for partition, target in targets.items()
                for question_type, target in (
                    ("direct_lookup", round(target * 0.70) // 2),
                    ("compliance_style", round(target * 0.70) // 2),
                    ("multi_rule", round(target * 0.15)),
                    (UNANSWERABLE_TYPE, target - round(target * 0.70) - round(target * 0.15)),
                )
            ),
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Use five eligible chunks and print all prompts/results.",
    )
    parser.add_argument(
        "--max-calls", type=int, help="Maximum uncached provider requests for this invocation."
    )
    parser.add_argument(
        "--max-candidates", type=int, help="Optional QA candidate cap, separate from API-call cap."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--qa-dir", type=Path, default=QA_DIR)
    parser.add_argument(
        "--estimate",
        action="store_true",
        help="Print target totals and uncached call plan without contacting a provider.",
    )
    parser.add_argument(
        "--near-duplicate-threshold", type=float, default=DEFAULT_NEAR_DUPLICATE_THRESHOLD
    )
    args = parser.parse_args()
    if args.estimate:
        print(json.dumps(target_call_plan(), indent=2))
        return
    if args.max_calls is None:
        if args.dry_run:
            args.max_calls = 15
        else:
            parser.error(
                "--max-calls is required for generation; use --dry-run for the five-chunk preview."
            )
    if args.max_calls < 0:
        parser.error("--max-calls must be non-negative")

    from qa.llm import CachedLLM, CallBudgetExceeded, LLMCallError

    client = CachedLLM(max_calls=args.max_calls)
    if args.dry_run:
        chunks = _load_prompts_and_chunks(SOURCE_VERSION, args.data_dir)
        try:
            result = run_dry_run(client, chunks, dry_run=True)
        except (LLMCallError, CallBudgetExceeded) as error:
            print(f"Dry-run stopped: {error}", file=sys.stderr)
            if isinstance(error, LLMCallError) and "LLM_API_KEY" in str(error):
                print(
                    "Configure LLM_API_KEY in the process environment and retry.", file=sys.stderr
                )
            else:
                print(
                    "Increase --max-calls or rerun to resume from the local cache.", file=sys.stderr
                )
            raise SystemExit(2) from None
        print(f"Dry-run summary: {json.dumps(result, sort_keys=True)}")
        sample_cost = result["total_usage_cost_usd"]
        if sample_cost is None:
            print("Measured token-derived cost unavailable for this provider/model.")
        else:
            print(f"Measured token-derived cost this run: ${sample_cost:.6f} USD")
        plan = target_call_plan()
        uncached_rows = [row for row in client.usage if not row["cache_hit"]]
        projected = (
            sample_cost / len(uncached_rows) * plan["uncached_calls"]
            if uncached_rows and sample_cost is not None
            else None
        )
        print(f"Projected full-run uncached requests: {plan['uncached_calls']}")
        if projected is not None:
            print(f"Rough projected full-run token-derived cost: ${projected:.4f} USD")
        else:
            print("Full-run cost projection unavailable: no uncached priced sample calls.")
        write_data_card(
            provider=client.provider,
            model=client.model,
            generated_at=datetime.now(UTC).date().isoformat(),
            stats={
                "by_partition_type": {
                    "dry-run": {
                        question_type: {
                            "candidates": values.get("candidates", 0),
                            "accepted": values.get("accepted", 0),
                            "rejected": values.get("rejected", 0),
                        }
                        for question_type, values in result["questions"].items()
                    }
                },
                **result,
            },
            complete=False,
        )
        return

    deduplicator = SemanticDeduplicator(args.near_duplicate_threshold)
    try:
        result = run_generation(
            client,
            data_dir=args.data_dir,
            qa_dir=args.qa_dir,
            deduplicator=deduplicator,
            max_candidates=args.max_candidates,
        )
    except (CallBudgetExceeded, LLMCallError) as error:
        print(f"Generation stopped: {error}", file=sys.stderr)
        print(f"Uncached API attempts: {client.calls_this_run}", file=sys.stderr)
        cost = _run_cost_usd(client)
        if cost is None:
            print("Estimated metered cost unavailable for this provider/model.", file=sys.stderr)
        else:
            print(f"Estimated metered cost this run: ${cost:.6f} USD", file=sys.stderr)
        print(
            "Any accepted rows were persisted; rerun with the same cache to resume.",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["total_usage_cost_usd"] is None:
        print("Estimated metered cost unavailable for this provider/model.")
    else:
        print(f"Estimated metered cost this run: ${result['total_usage_cost_usd']:.6f} USD")


if __name__ == "__main__":
    main()
