"""Generate and validate resumable synthetic QA partitions from local rule chunks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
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
    temporal_tag: str = "not_temporal",
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "question": question.strip(),
        "type": question_type,
        "gold_chunk_ids": [str(chunk["chunk_id"]) for chunk in chunks],
        "gold_rule_ids": sorted({str(chunk["rule_id"]) for chunk in chunks}),
        "partition": partition,
        "corpus_version": corpus_version,
        "generator_model": model,
        "temporal_tag": temporal_tag,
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


def _call(
    client: Any,
    prompt: str,
    label: str,
    dry_run: bool,
    max_output_tokens: int,
    chunk_ids: list[str] | None = None,
) -> str:
    if dry_run:
        print(f"\n===== PROMPT: {label} =====\n{prompt}")
    result = client.complete(
        prompt,
        max_output_tokens=max_output_tokens,
        call_label=label,
        chunk_ids=chunk_ids,
    )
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
    results = _validate_answerable_batch(
        client,
        [
            {
                "candidate_id": "candidate-0",
                "question": question,
                "short_gold_answer": answer,
                "chunks": chunks,
            }
        ],
        dry_run,
    )
    return results["candidate-0"]


def _validate_answerable_batch(
    client: Any,
    candidates: list[dict[str, Any]],
    dry_run: bool,
) -> dict[str, tuple[bool, str]]:
    rendered = [
        {
            "candidate_id": candidate["candidate_id"],
            "question": candidate["question"],
            "proposed_short_gold_answer": candidate["short_gold_answer"],
            "gold_chunks": [
                {
                    "chunk_id": chunk["chunk_id"],
                    "rule_id": chunk["rule_id"],
                    "text": chunk["text"],
                }
                for chunk in candidate["chunks"]
            ],
        }
        for candidate in candidates
    ]
    chunk_ids = sorted(
        {str(chunk["chunk_id"]) for candidate in candidates for chunk in candidate["chunks"]}
    )
    prompt = prompt_template(
        "validate_answerable_batch.md",
        CANDIDATES_JSON=json.dumps(rendered, ensure_ascii=False, indent=2),
    )
    try:
        result = parse_json(
            _call(
                client,
                prompt,
                f"answerable validation batch ({len(candidates)})",
                dry_run,
                1200,
                chunk_ids,
            )
        )
    except (json.JSONDecodeError, TypeError):
        return {
            str(candidate["candidate_id"]): (False, "invalid_validator_json")
            for candidate in candidates
        }
    by_id = {
        str(item.get("candidate_id", "")): item
        for item in result.get("validations", [])
        if isinstance(item, dict)
    }
    verdicts = {}
    for candidate in candidates:
        candidate_id = str(candidate["candidate_id"])
        item = by_id.get(candidate_id, {})
        valid = all(
            item.get(field) is True
            for field in ("answerable_from_gold", "answer_faithful", "natural_team_question")
        )
        reason = str(item.get("reason", "missing_validator_result"))
        verdicts[candidate_id] = (valid, reason)
        if dry_run:
            print(
                f"Parsed validation verdict {candidate_id}: {json.dumps(item, ensure_ascii=False)}"
            )
    return verdicts


def _validate_unanswerable_batch(
    client: Any,
    candidates: list[dict[str, Any]],
    dry_run: bool,
) -> dict[str, tuple[bool, str]]:
    rendered = [
        {
            "candidate_id": candidate["candidate_id"],
            "question": candidate["question"],
            "top_10_retrieved_chunks": [
                {"chunk_id": chunk["chunk_id"], "rule_id": chunk["rule_id"], "text": chunk["text"]}
                for chunk in candidate["retrieved_chunks"]
            ],
        }
        for candidate in candidates
    ]
    chunk_ids = sorted(
        {
            str(chunk["chunk_id"])
            for candidate in candidates
            for chunk in candidate["retrieved_chunks"]
        }
    )
    prompt = prompt_template(
        "validate_unanswerable_batch.md",
        CANDIDATES_JSON=json.dumps(rendered, ensure_ascii=False, indent=2),
    )
    try:
        result = parse_json(
            _call(
                client,
                prompt,
                f"unanswerable validation batch ({len(candidates)})",
                dry_run,
                1200,
                chunk_ids,
            )
        )
    except (json.JSONDecodeError, TypeError):
        return {
            str(candidate["candidate_id"]): (False, "invalid_validator_json")
            for candidate in candidates
        }
    by_id = {
        str(item.get("candidate_id", "")): item
        for item in result.get("validations", [])
        if isinstance(item, dict)
    }
    verdicts = {}
    for candidate in candidates:
        candidate_id = str(candidate["candidate_id"])
        item = by_id.get(candidate_id, {})
        valid = (
            item.get("none_of_chunks_answer") is True and item.get("natural_team_question") is True
        )
        reason = str(item.get("reason", "missing_validator_result"))
        verdicts[candidate_id] = (valid, reason)
        if dry_run:
            print(
                f"Parsed validation verdict {candidate_id}: {json.dumps(item, ensure_ascii=False)}"
            )
    return verdicts


def _record_rejection(
    rejections: list[dict[str, Any]],
    partition: str,
    question_type: str,
    reason: str,
    temporal_tag: str = "not_temporal",
) -> None:
    rejections.append(
        {
            "partition": partition,
            "type": question_type,
            "reason": reason,
            "temporal_tag": temporal_tag,
        }
    )


def _combined_usage(*clients: Any) -> list[dict[str, Any]]:
    rows = []
    seen = set()
    for client in clients:
        if client is None:
            continue
        for row in client.usage:
            marker = (row.get("prompt_sha256"), row.get("timestamp"), row.get("cache_hit"))
            if marker not in seen:
                rows.append(row)
                seen.add(marker)
    return rows


def _run_cost_usd(client: Any, validator_client: Any | None = None) -> float | None:
    usage = _combined_usage(client, validator_client)
    billed_rows = [row for row in usage if not row["cache_hit"]]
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
    validator_provider: str | None = None,
    validator_model: str | None = None,
    shared_validator_model: bool = True,
) -> None:
    cost = stats.get("total_usage_cost_usd")
    cost_text = "unavailable for this provider/model" if cost is None else f"${float(cost):.6f} USD"
    rejection_lines = [
        "| Partition | Temporal tag | Type | Candidates | Accepted | Rejected | Rejection rate |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for partition, tag_stats in sorted(stats.get("by_partition_tag_type", {}).items()):
        for temporal_tag, type_stats in sorted(tag_stats.items()):
            for question_type, values in sorted(type_stats.items()):
                candidates = values.get("candidates", 0)
                rejected = values.get("rejected", 0)
                rate = rejected / candidates if candidates else 0.0
                rejection_lines.append(
                    f"| {partition} | {temporal_tag} | {question_type} | {candidates} | {values.get('accepted', 0)} | {rejected} | {rate:.2%} |"
                )
    rejection_reasons = [
        "| Temporal tag | Type | Rejection reason | Count |",
        "|---|---|---|---:|",
    ]
    for temporal_tag, type_reasons in sorted(stats.get("rejection_reasons", {}).items()):
        for question_type, reasons in sorted(type_reasons.items()):
            for reason, count in sorted(reasons.items()):
                rejection_reasons.append(
                    f"| {temporal_tag} | {question_type} | {reason} | {count} |"
                )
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
        f"- Generator model: `{provider}/{model}`",
        f"- Validator model: `{validator_provider or provider}/{validator_model or model}`",
        f"- Generator/validator setup: {'same model with a separate validator prompt (warning emitted)' if shared_validator_model else 'distinct validator model configured via VALIDATOR_PROVIDER/VALIDATOR_MODEL'}.",
        f"- Generation date (UTC): `{generated_at}`",
        "- Prompt templates: `qa/prompts/chunk_questions.md`, `multi_rule.md`, `unanswerable.md`, `validate_answerable_batch.md`, and `validate_unanswerable_batch.md`.",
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
        generated = parse_json(_call(client, prompt, "unanswerable generation", dry_run, 300, []))
    except (json.JSONDecodeError, TypeError):
        return None, "invalid_generation_json"
    question = str(generated.get("question", "")).strip()
    reasons = quality_reasons(question, [])
    if reasons:
        return None, ",".join(reasons)
    retrieved = retriever.search(question, k=10)
    return (
        {
            "candidate_id": f"unanswerable-{question_index}",
            "question": question,
            "type": UNANSWERABLE_TYPE,
            "gold_chunk_ids": [],
            "gold_rule_ids": [],
            "partition": "",
            "corpus_version": corpus_version,
            "generator_model": client.model,
            "temporal_tag": "not_applicable",
            "retrieved_chunks": retrieved,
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
    validator_client: Any | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    validator_client = validator_client or client
    sample = [chunk for chunk in chunks if _eligible(chunk)][:5]
    if len(sample) < 5:
        raise ValueError("Dry-run needs five eligible chunks in the source corpus.")
    summary: dict[str, Counter[str]] = defaultdict(Counter)
    rejection_reasons: Counter[tuple[str, str]] = Counter()
    candidates: list[dict[str, Any]] = []
    for chunk in sample:
        prompt = prompt_template(
            "chunk_questions.md",
            RULE_ID=str(chunk["rule_id"]),
            SECTION_PATH=" > ".join(map(str, chunk.get("section_path", []))),
            CHUNK_TEXT=_chunk_text(chunk),
        )
        generated = parse_json(
            _call(
                client,
                prompt,
                "direct and compliance generation",
                dry_run,
                900,
                [str(chunk["chunk_id"])],
            )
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
            print(
                f"Parsed question {chunk['chunk_id']} / {question_type}: "
                f"{json.dumps({'question': question, 'short_gold_answer': answer}, ensure_ascii=False)}"
            )
            if quality_reasons(question, [_chunk_text(chunk)]):
                reasons = quality_reasons(question, [_chunk_text(chunk)])
                summary[question_type]["rejected"] += 1
                summary[question_type]["quality_rejected"] += 1
                for reason in reasons:
                    rejection_reasons[(question_type, reason)] += 1
                continue
            candidates.append(
                {
                    "candidate_id": f"{chunk['chunk_id']}:{question_type}",
                    "type": question_type,
                    "question": question,
                    "short_gold_answer": answer,
                    "chunks": [chunk],
                }
            )
    sibling_pair = next(
        (siblings[:2] for siblings in _group_chunks(sample).values() if len(siblings) >= 2),
        None,
    )
    if sibling_pair:
        multi_prompt = prompt_template(
            "multi_rule.md", SOURCES_JSON=_render_gold_chunks(sibling_pair)
        )
        multi_generated = parse_json(
            _call(
                client,
                multi_prompt,
                "dry-run multi-rule generation",
                dry_run,
                600,
                [str(chunk["chunk_id"]) for chunk in sibling_pair],
            )
        )
        multi_question = str(multi_generated.get("question", ""))
        multi_answer = str(multi_generated.get("short_gold_answer", ""))
        print(
            "Parsed question (multi_rule): "
            + json.dumps(
                {"question": multi_question, "short_gold_answer": multi_answer}, ensure_ascii=False
            )
        )
        summary["multi_rule"]["candidates"] += 1
        reasons = quality_reasons(multi_question, [_chunk_text(chunk) for chunk in sibling_pair])
        if reasons:
            summary["multi_rule"]["rejected"] += 1
            summary["multi_rule"]["quality_rejected"] += 1
            for reason in reasons:
                rejection_reasons[("multi_rule", reason)] += 1
        else:
            candidates.append(
                {
                    "candidate_id": "dry-run:multi_rule",
                    "type": "multi_rule",
                    "question": multi_question,
                    "short_gold_answer": multi_answer,
                    "chunks": sibling_pair,
                }
            )
    for start in range(0, len(candidates), 10):
        batch = candidates[start : start + 10]
        verdicts = _validate_answerable_batch(validator_client, batch, dry_run)
        for candidate in batch:
            question_type = str(candidate["type"])
            valid, reason = verdicts[str(candidate["candidate_id"])]
            if valid:
                summary[question_type]["accepted"] += 1
            else:
                summary[question_type]["rejected"] += 1
                summary[question_type]["validation_rejected"] += 1
                rejection_reasons[(question_type, f"validation:{reason}")] += 1
    all_chunks = [chunk for chunk in chunks if _eligible(chunk)]
    context_text = "\n".join(
        f"{' > '.join(map(str, chunk.get('section_path', [])))}: {chunk['text']}"
        for chunk in sample
    )
    unanswerable_prompt = prompt_template(
        "unanswerable.md", CONTEXT_TEXT=context_text, CANDIDATE_INDEX="dry-run"
    )
    unanswerable_generated = parse_json(
        _call(client, unanswerable_prompt, "dry-run unanswerable generation", dry_run, 300)
    )
    unanswerable_question = str(unanswerable_generated.get("question", "")).strip()
    print(f"Parsed question (unanswerable): {json.dumps({'question': unanswerable_question})}")
    summary[UNANSWERABLE_TYPE]["candidates"] += 1
    unanswerable_reasons = quality_reasons(unanswerable_question, [])
    if unanswerable_reasons:
        summary[UNANSWERABLE_TYPE]["rejected"] += 1
        summary[UNANSWERABLE_TYPE]["quality_rejected"] += 1
        for reason in unanswerable_reasons:
            rejection_reasons[(UNANSWERABLE_TYPE, reason)] += 1
    else:
        from retrieval.hybrid import BM25Index

        bm25 = BM25Index([str(chunk["text"]) for chunk in all_chunks])
        ranked_ids = bm25.rank(unanswerable_question, 10)
        retrieved_chunks = [
            {**all_chunks[index], "score": bm25.scores(unanswerable_question)[index]}
            for index in ranked_ids
        ]
        unanswerable_candidate = {
            "candidate_id": "dry-run:unanswerable",
            "question": unanswerable_question,
            "retrieved_chunks": retrieved_chunks,
        }
        unanswerable_verdict = _validate_unanswerable_batch(
            validator_client, [unanswerable_candidate], dry_run
        )["dry-run:unanswerable"]
        if unanswerable_verdict[0]:
            summary[UNANSWERABLE_TYPE]["accepted"] += 1
        else:
            summary[UNANSWERABLE_TYPE]["rejected"] += 1
            summary[UNANSWERABLE_TYPE]["validation_rejected"] += 1
            rejection_reasons[(UNANSWERABLE_TYPE, f"validation:{unanswerable_verdict[1]}")] += 1
    usage = list(client.usage)
    if validator_client is not client:
        usage.extend(validator_client.usage)
    call_costs: dict[str, dict[str, float]] = defaultdict(
        lambda: {"cost": 0.0, "prompt_tokens": 0.0, "completion_tokens": 0.0}
    )
    for row in usage:
        ids = sorted(set(map(str, row.get("chunk_ids", []))))
        if not ids:
            continue
        cost = float(row.get("estimated_cost_usd") or 0.0)
        for chunk_id in ids:
            call_costs[chunk_id]["cost"] += cost / len(ids)
            call_costs[chunk_id]["prompt_tokens"] += int(row.get("prompt_tokens", 0)) / len(ids)
            call_costs[chunk_id]["completion_tokens"] += int(row.get("completion_tokens", 0)) / len(
                ids
            )
    billed_rows = [row for row in usage if not row["cache_hit"]]
    cost = (
        None
        if any(row.get("estimated_cost_usd") is None for row in billed_rows)
        else sum(float(row.get("estimated_cost_usd") or 0.0) for row in billed_rows)
    )
    return {
        "sampled_chunks": len(sample),
        "api_calls_this_run": sum(int(row.get("api_attempts", 0)) for row in usage),
        "questions": {key: dict(value) for key, value in summary.items()},
        "prompt_tokens_this_run": sum(int(row["prompt_tokens"]) for row in usage),
        "completion_tokens_this_run": sum(int(row["completion_tokens"]) for row in usage),
        "total_usage_cost_usd": cost,
        "cost_per_chunk": dict(call_costs),
        "cache_hits": sum(bool(row["cache_hit"]) for row in usage),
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
        calls += single // 2 + multi + unanswerable
    answerable_count = questions["single_answerable"] + questions["multi_rule"]
    validation_calls = (answerable_count + 9) // 10 + (questions["unanswerable"] + 9) // 10
    calls += validation_calls
    single_generation_calls = questions["single_answerable"] // 2
    multi_generation_calls = questions["multi_rule"]
    unanswerable_generation_calls = questions["unanswerable"]
    answerable_validation_calls = (answerable_count + 9) // 10
    unanswerable_validation_calls = (questions["unanswerable"] + 9) // 10
    return {
        **questions,
        "total_questions": sum(targets.values()),
        "single_generation_calls": single_generation_calls,
        "multi_generation_calls": multi_generation_calls,
        "unanswerable_generation_calls": unanswerable_generation_calls,
        "answerable_validation_calls": answerable_validation_calls,
        "unanswerable_validation_calls": unanswerable_validation_calls,
        "generation_calls": calls - validation_calls,
        "validation_calls": validation_calls,
        "uncached_calls": calls,
    }


def run_generation(
    client: Any,
    *,
    validator_client: Any | None = None,
    targets: dict[str, int] = TARGETS,
    data_dir: Path = DATA_DIR,
    qa_dir: Path = QA_DIR,
    dry_run: bool = False,
    deduplicator: SemanticDeduplicator | None = None,
    max_candidates: int | None = None,
) -> dict[str, Any]:
    from qa.splits import build_rule_assignments, load_split_data, temporal_rule_tags

    validator_client = validator_client or client

    chunks_by_version, temporal_rule_ids, _ = load_split_data(data_dir)
    temporal_tags = temporal_rule_tags(
        temporal_rule_ids, chunks_by_version["2025_v1.1"], chunks_by_version["2026_v1.1"]
    )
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

    def reject(
        partition: str, question_type: str, reason: str, temporal_tag: str = "not_temporal"
    ) -> None:
        _record_rejection(rejections, partition, question_type, reason, temporal_tag)
        write_jsonl_atomic(rejection_path, rejections)

    retrievers: dict[str, Any] = {}

    pending_answerable: list[dict[str, Any]] = []
    pending_unanswerable: list[dict[str, Any]] = []

    def tag_for_chunks(gold_chunks: list[dict[str, Any]]) -> str:
        tags = {
            temporal_tags[str(chunk["rule_id"])]
            for chunk in gold_chunks
            if str(chunk["rule_id"]) in temporal_tags
        }
        if not tags:
            return "not_temporal"
        return next(iter(tags)) if len(tags) == 1 else "mixed"

    def flush_answerable() -> None:
        batch = pending_answerable[:10]
        if not batch:
            return
        del pending_answerable[: len(batch)]
        verdicts = _validate_answerable_batch(validator_client, batch, dry_run)
        for candidate in batch:
            partition = str(candidate["partition"])
            question_type = str(candidate["type"])
            valid, reason = verdicts[str(candidate["candidate_id"])]
            if not valid:
                reject(
                    partition,
                    question_type,
                    f"validation:{reason}",
                    str(candidate["temporal_tag"]),
                )
                continue
            if not deduplicator.accept(str(candidate["question"])):
                reject(partition, question_type, "near_duplicate", str(candidate["temporal_tag"]))
                continue
            record = _qa_record(
                question=str(candidate["question"]),
                question_type=question_type,
                chunks=candidate["chunks"],
                corpus_version=str(candidate["corpus_version"]),
                partition=partition,
                model=client.model,
                answer=str(candidate["short_gold_answer"]),
                temporal_tag=str(candidate["temporal_tag"]),
            )
            prior[partition].append(record)
            _persist_partition(partition, prior[partition], qa_dir)

    def flush_unanswerable() -> None:
        batch = pending_unanswerable[:10]
        if not batch:
            return
        del pending_unanswerable[: len(batch)]
        verdicts = _validate_unanswerable_batch(validator_client, batch, dry_run)
        for candidate in batch:
            partition = str(candidate["partition"])
            valid, reason = verdicts[str(candidate["candidate_id"])]
            if not valid:
                reject(partition, UNANSWERABLE_TYPE, f"validation:{reason}", "not_applicable")
                continue
            if not deduplicator.accept(str(candidate["question"])):
                reject(partition, UNANSWERABLE_TYPE, "near_duplicate", "not_applicable")
                continue
            record = {key: value for key, value in candidate.items() if key != "retrieved_chunks"}
            prior[partition].append(record)
            _persist_partition(partition, prior[partition], qa_dir)

    def stage_candidate(
        partition: str,
        question_type: str,
        question: str,
        answer: str,
        gold_chunks: list[dict[str, Any]],
        corpus_version: str,
    ) -> None:
        candidate_checks[(partition, question_type)] += 1
        temporal_tag = tag_for_chunks(gold_chunks)
        quality = quality_reasons(question, [_chunk_text(chunk) for chunk in gold_chunks])
        if quality:
            reject(partition, question_type, ",".join(quality), temporal_tag)
            return
        pending_answerable.append(
            {
                "candidate_id": f"{partition}:{candidate_checks[(partition, question_type)]}",
                "partition": partition,
                "type": question_type,
                "question": question,
                "short_gold_answer": answer,
                "chunks": gold_chunks,
                "corpus_version": corpus_version,
                "temporal_tag": temporal_tag,
            }
        )
        if len(pending_answerable) >= 10:
            flush_answerable()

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
                    _call(
                        client,
                        prompt,
                        f"{partition} single questions",
                        dry_run,
                        900,
                        [str(chunk["chunk_id"])],
                    )
                )
            except (json.JSONDecodeError, TypeError):
                for question_type, needed in singles_need.items():
                    if needed > 0:
                        candidate_checks[(partition, question_type)] += 1
                        reject(
                            partition,
                            question_type,
                            "invalid_generation_json",
                            tag_for_chunks([chunk]),
                        )
                continue
            for question_type in ("direct_lookup", "compliance_style"):
                if singles_need[question_type] <= 0 or question_type in prior_types:
                    continue
                candidate = generated.get(question_type, {})
                if not isinstance(candidate, dict):
                    candidate = {}
                stage_candidate(
                    partition,
                    question_type,
                    str(candidate.get("question", "")),
                    str(candidate.get("short_gold_answer", "")),
                    [chunk],
                    SOURCE_VERSION,
                )
                singles_need[question_type] = max(
                    single_target // 2
                    - sum(1 for row in prior[partition] if row["type"] == question_type)
                    - sum(
                        candidate["type"] == question_type and candidate["partition"] == partition
                        for candidate in pending_answerable
                    ),
                    0,
                )
            if max_candidates is not None and sum(candidate_checks.values()) >= max_candidates:
                break

        flush_answerable()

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
                    _call(
                        client,
                        prompt,
                        f"{partition} multi-rule",
                        dry_run,
                        600,
                        [str(left["chunk_id"]), str(right["chunk_id"])],
                    )
                )
            except (json.JSONDecodeError, TypeError):
                candidate_checks[(partition, "multi_rule")] += 1
                reject(
                    partition,
                    "multi_rule",
                    "invalid_generation_json",
                    tag_for_chunks([left, right]),
                )
                continue
            if not isinstance(generated.get("question"), str) or not isinstance(
                generated.get("short_gold_answer"), str
            ):
                candidate_checks[(partition, "multi_rule")] += 1
                reject(
                    partition,
                    "multi_rule",
                    "invalid_generation_shape",
                    tag_for_chunks([left, right]),
                )
                continue
            stage_candidate(
                partition,
                "multi_rule",
                str(generated.get("question", "")),
                str(generated.get("short_gold_answer", "")),
                [left, right],
                SOURCE_VERSION,
            )
            multi_need = max(
                multi_target
                - sum(1 for row in prior[partition] if row["type"] == "multi_rule")
                - sum(
                    candidate["type"] == "multi_rule" and candidate["partition"] == partition
                    for candidate in pending_answerable
                ),
                0,
            )
            if max_candidates is not None and sum(candidate_checks.values()) >= max_candidates:
                break

        flush_answerable()

        unanswerable_need = max(
            unanswerable_target
            - sum(1 for row in prior[partition] if row["type"] == UNANSWERABLE_TYPE),
            0,
        )
        source_version = TEMPORAL_VERSION if partition == "shift_temporal" else SOURCE_VERSION
        if unanswerable_need > 0:
            if source_version not in retrievers:
                from retrieval.hybrid import HybridRetriever

                retrievers[source_version] = HybridRetriever.from_version(source_version)
            attempt = 0
            while unanswerable_need > 0 and attempt < max(10, unanswerable_target * 10):
                batch_goal = min(10, unanswerable_need)
                while len(pending_unanswerable) < batch_goal:
                    if (
                        max_candidates is not None
                        and sum(candidate_checks.values()) >= max_candidates
                    ):
                        break
                    candidate_checks[(partition, UNANSWERABLE_TYPE)] += 1
                    question_record, failure = _generate_unanswerable(
                        client,
                        attempt,
                        source_version,
                        retrievers[source_version],
                        dry_run,
                    )
                    attempt += 1
                    if question_record is None:
                        reject(partition, UNANSWERABLE_TYPE, failure, "not_applicable")
                    else:
                        question_record["partition"] = partition
                        pending_unanswerable.append(question_record)
                flush_unanswerable()
                unanswerable_need = max(
                    unanswerable_target
                    - sum(1 for row in prior[partition] if row["type"] == UNANSWERABLE_TYPE),
                    0,
                )
                if max_candidates is not None and sum(candidate_checks.values()) >= max_candidates:
                    break

        if dry_run:
            break

    by_partition_type: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
    rejection_counts: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    tagged_counts: dict[tuple[str, str, str], Counter[str]] = defaultdict(Counter)
    rejection_reasons: dict[str, dict[str, Counter[str]]] = defaultdict(
        lambda: defaultdict(Counter)
    )
    for row in rejections:
        rejection_counts[(str(row["partition"]), str(row["type"]))]["rejected"] += 1
        tagged_counts[
            (
                str(row["partition"]),
                str(row.get("temporal_tag", "not_temporal")),
                str(row["type"]),
            )
        ]["rejected"] += 1
        rejection_reasons[str(row.get("temporal_tag", "not_temporal"))][str(row["type"])][
            str(row["reason"])
        ] += 1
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
        for row in rows:
            tagged_counts[
                (
                    partition,
                    str(row.get("temporal_tag", "not_temporal")),
                    str(row["type"]),
                )
            ]["accepted"] += 1
    by_partition_tag_type: dict[str, dict[str, dict[str, dict[str, int]]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    for (partition, temporal_tag, question_type), counts in tagged_counts.items():
        accepted = counts["accepted"]
        rejected = counts["rejected"]
        by_partition_tag_type[partition][temporal_tag][question_type] = {
            "candidates": accepted + rejected,
            "accepted": accepted,
            "rejected": rejected,
        }
    usage = _combined_usage(client, validator_client)
    result = {
        "by_partition_type": by_partition_type,
        "by_partition_tag_type": by_partition_tag_type,
        "accepted": dict(Counter(str(row["type"]) for rows in prior.values() for row in rows)),
        "rejections": len(rejections),
        "api_calls_this_run": client.budget.calls_this_run,
        "prompt_tokens_this_run": sum(int(row["prompt_tokens"]) for row in usage),
        "completion_tokens_this_run": sum(int(row["completion_tokens"]) for row in usage),
        "total_usage_cost_usd": _run_cost_usd(client, validator_client),
        "rejection_reasons": {
            temporal_tag: {
                question_type: dict(reasons) for question_type, reasons in type_reasons.items()
            }
            for temporal_tag, type_reasons in rejection_reasons.items()
        },
    }
    if not dry_run:
        rejection_reason_counts: dict[str, dict[str, Counter[str]]] = defaultdict(
            lambda: defaultdict(Counter)
        )
        for row in rejections:
            rejection_reason_counts[str(row.get("temporal_tag", "not_temporal"))][str(row["type"])][
                str(row["reason"])
            ] += 1
        write_data_card(
            provider=client.provider,
            model=client.model,
            generated_at=datetime.now(UTC).date().isoformat(),
            stats=result,
            validator_provider=validator_client.provider,
            validator_model=validator_client.model,
            shared_validator_model=(
                client.provider == validator_client.provider
                and client.model == validator_client.model
            ),
            rejection_reasons={
                temporal_tag: {
                    question_type: dict(reasons) for question_type, reasons in type_reasons.items()
                }
                for temporal_tag, type_reasons in rejection_reason_counts.items()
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


def _project_full_run_cost(usage: list[dict[str, Any]], plan: dict[str, int]) -> float | None:
    if any(
        (
            row.get("historical_estimated_cost_usd")
            if row.get("cache_hit")
            else row.get("estimated_cost_usd")
        )
        is None
        for row in usage
    ):
        return None
    categories = {
        "single_generation_calls": [
            row for row in usage if row.get("call_label") == "direct and compliance generation"
        ],
        "multi_generation_calls": [
            row for row in usage if row.get("call_label") == "dry-run multi-rule generation"
        ],
        "unanswerable_generation_calls": [
            row for row in usage if row.get("call_label") == "dry-run unanswerable generation"
        ],
    }
    validation_rows = [row for row in usage if "validation batch" in str(row.get("call_label", ""))]
    answerable_validation = [
        row for row in validation_rows if str(row["call_label"]).startswith("answerable ")
    ]
    unanswerable_validation = [
        row for row in validation_rows if str(row["call_label"]).startswith("unanswerable ")
    ]

    def cost_per_call(rows: list[dict[str, Any]]) -> float | None:
        if not rows:
            return None
        return sum(
            float(
                row.get("historical_estimated_cost_usd")
                if row.get("cache_hit")
                else row.get("estimated_cost_usd") or 0.0
            )
            for row in rows
        ) / len(rows)

    projection = 0.0
    for key, rows in categories.items():
        unit_cost = cost_per_call(rows)
        if unit_cost is None:
            return None
        projection += unit_cost * plan[key]

    def cost_per_candidate(rows: list[dict[str, Any]]) -> float | None:
        candidate_count = sum(
            int(re.search(r"\((\d+)\)$", str(row.get("call_label", ""))).group(1))
            for row in rows
            if re.search(r"\((\d+)\)$", str(row.get("call_label", "")))
        )
        if not candidate_count:
            return None
        return (
            sum(
                float(
                    row.get("historical_estimated_cost_usd")
                    if row.get("cache_hit")
                    else row.get("estimated_cost_usd") or 0.0
                )
                for row in rows
            )
            / candidate_count
        )

    answerable_unit = cost_per_candidate(answerable_validation)
    unanswerable_unit = cost_per_candidate(unanswerable_validation)
    if answerable_unit is None or unanswerable_unit is None:
        return None
    projection += answerable_unit * (plan["single_answerable"] + plan["multi_rule"])
    projection += unanswerable_unit * plan["unanswerable"]
    return projection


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
        "--daily-cap",
        type=int,
        default=int(os.environ["QA_DAILY_CALL_CAP"])
        if os.environ.get("QA_DAILY_CALL_CAP")
        else None,
        help="Persistent maximum uncached requests per UTC day (also configurable as QA_DAILY_CALL_CAP).",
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
    if args.daily_cap is not None and args.daily_cap < 0:
        parser.error("--daily-cap must be non-negative")

    from qa.llm import (
        CachedLLM,
        CallBudget,
        CallBudgetExceeded,
        DailyBudgetReached,
        LLMCallError,
        selected_model,
        selected_provider,
    )

    budget = CallBudget(args.max_calls, args.daily_cap, args.qa_dir / "daily_budget.json")
    provider = selected_provider()
    model = selected_model(provider)
    validator_provider = os.environ.get("VALIDATOR_PROVIDER", provider).strip().lower()
    if validator_provider not in {"gemini", "openai"}:
        parser.error("VALIDATOR_PROVIDER must be either 'gemini' or 'openai'.")
    validator_model = os.environ.get("VALIDATOR_MODEL", "").strip() or selected_model(
        validator_provider
    )
    shared_validator_model = provider == validator_provider and model == validator_model
    client = CachedLLM(
        provider=provider,
        model=model,
        max_calls=args.max_calls,
        daily_cap=args.daily_cap,
        budget=budget,
    )
    validator_client = (
        client
        if shared_validator_model
        else CachedLLM(
            provider=validator_provider,
            model=validator_model,
            max_calls=args.max_calls,
            daily_cap=args.daily_cap,
            budget=budget,
        )
    )
    if shared_validator_model:
        print(
            "WARNING: generator and validator share the same model; separate validation prompts are used."
        )
    else:
        print(f"Validator configured: {validator_provider}/{validator_model}")
    if args.dry_run:
        chunks = _load_prompts_and_chunks(SOURCE_VERSION, args.data_dir)
        write_data_card(
            provider=client.provider,
            model=client.model,
            generated_at=datetime.now(UTC).date().isoformat(),
            stats={},
            complete=False,
            validator_provider=validator_client.provider,
            validator_model=validator_client.model,
            shared_validator_model=shared_validator_model,
        )
        try:
            result = run_dry_run(client, chunks, validator_client=validator_client, dry_run=True)
        except DailyBudgetReached as error:
            print(f"Daily call cap reached: {error}", file=sys.stderr)
            raise SystemExit(0) from None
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
        usage = _combined_usage(client, validator_client)
        projected = _project_full_run_cost(usage, plan)
        print("Dry-run token usage by call:")
        for row in usage:
            print(
                json.dumps(
                    {
                        "label": row.get("call_label"),
                        "chunks": row.get("chunk_ids", []),
                        "cache_hit": row.get("cache_hit"),
                        "prompt_tokens": row.get("prompt_tokens"),
                        "completion_tokens": row.get("completion_tokens"),
                        "incremental_cost_usd": row.get("estimated_cost_usd"),
                    },
                    ensure_ascii=False,
                )
            )
        print(
            "Measured cost per sampled chunk (shared validation and pair-generation costs allocated evenly):"
        )
        for chunk_id, values in sorted(result["cost_per_chunk"].items()):
            print(
                f"{chunk_id}: ${values['cost']:.8f} USD; "
                f"input_tokens={values['prompt_tokens']:.1f}; "
                f"output_tokens={values['completion_tokens']:.1f}"
            )
        print(f"Projected full-run request count: {plan['uncached_calls']}")
        print(
            "Call plan: "
            f"{plan['generation_calls']} generation + {plan['validation_calls']} validation "
            f"({plan['single_generation_calls']} per-chunk, "
            f"{plan['multi_generation_calls']} multi-rule, "
            f"{plan['unanswerable_generation_calls']} unanswerable generation)."
        )
        if projected is not None:
            print(f"Rough extrapolated full-run token-derived cost: ${projected:.4f} USD")
            print(
                "Projection uses nominal target call counts and sample token rates; "
                "rejections, retries, and variable prompt lengths can change actual usage."
            )
        else:
            print("Full-run cost projection unavailable: a measured sample rate is missing.")
        write_data_card(
            provider=client.provider,
            model=client.model,
            generated_at=datetime.now(UTC).date().isoformat(),
            stats={
                **result,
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
                "by_partition_tag_type": {
                    "dry-run": {
                        (
                            "not_applicable"
                            if question_type == UNANSWERABLE_TYPE
                            else "not_temporal"
                        ): {
                            question_type: {
                                "candidates": values.get("candidates", 0),
                                "accepted": values.get("accepted", 0),
                                "rejected": values.get("rejected", 0),
                            }
                        }
                        for question_type, values in result["questions"].items()
                    }
                },
                "rejection_reasons": {
                    "not_temporal": {
                        question_type: reasons
                        for question_type, reasons in result["rejection_reasons"].items()
                        if question_type != UNANSWERABLE_TYPE
                    },
                    "not_applicable": {
                        UNANSWERABLE_TYPE: result["rejection_reasons"].get(UNANSWERABLE_TYPE, {})
                    },
                },
            },
            complete=False,
            validator_provider=validator_provider,
            validator_model=validator_model,
            shared_validator_model=shared_validator_model,
        )
        return

    deduplicator = SemanticDeduplicator(args.near_duplicate_threshold)
    write_data_card(
        provider=client.provider,
        model=client.model,
        generated_at=datetime.now(UTC).date().isoformat(),
        stats={},
        complete=False,
        validator_provider=validator_client.provider,
        validator_model=validator_client.model,
        shared_validator_model=shared_validator_model,
    )
    try:
        result = run_generation(
            client,
            validator_client=validator_client,
            data_dir=args.data_dir,
            qa_dir=args.qa_dir,
            deduplicator=deduplicator,
            max_candidates=args.max_candidates,
        )
    except DailyBudgetReached as error:
        print(f"Daily call cap reached: {error}", file=sys.stderr)
        print(
            "Accepted rows and cached responses were persisted; rerun after the UTC date changes.",
            file=sys.stderr,
        )
        raise SystemExit(0) from None
    except (CallBudgetExceeded, LLMCallError) as error:
        print(f"Generation stopped: {error}", file=sys.stderr)
        print(f"Uncached API attempts: {budget.calls_this_run}", file=sys.stderr)
        cost = _run_cost_usd(client, validator_client)
        if cost is None:
            print("Estimated metered cost unavailable for this provider/model.", file=sys.stderr)
        else:
            print(f"Estimated metered cost this run: ${cost:.6f} USD", file=sys.stderr)
        print(
            "Accepted rows and cached responses were persisted; rerun to resume. Daily-cap stops resume when the UTC date changes.",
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
