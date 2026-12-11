"""Evaluate generated QA partitions without tuning retrieval parameters."""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Any

from eval.metrics import mean_reciprocal_rank, recall_at_k
from retrieval.hybrid import HybridRetriever

ROOT = Path(__file__).resolve().parents[1]
QA_DIR = ROOT / "data" / "qa"
REPORT_PATH = ROOT / "docs" / "baseline_results.md"
PARTITIONS = ("calibration", "test_iid", "shift_section", "shift_temporal")
METHODS = ("dense", "bm25", "fused")
EMBEDDING_TEXTS = ("plain", "augmented")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def percentile(values: list[float], value: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(value * len(ordered)) - 1)
    return ordered[index]


def score_summary(values: list[float]) -> str:
    if not values:
        return "n/a"
    return (
        f"n={len(values)}, min={min(values):.4f}, median={median(values):.4f}, "
        f"p90={percentile(values, 0.90):.4f}, max={max(values):.4f}"
    )


def format_metric(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def evaluate_partition(
    rows: list[dict[str, Any]],
    *,
    partition: str,
    embedding_text: str,
    retriever_factory=HybridRetriever.from_version,
) -> list[dict[str, Any]]:
    if not rows:
        return []
    versions = {str(row["corpus_version"]) for row in rows}
    if len(versions) != 1:
        raise ValueError(f"Partition {partition} contains more than one source corpus.")
    version = versions.pop()
    retriever = retriever_factory(version, embedding_mode=embedding_text)
    rankings = retriever.rank_many([str(row["question"]) for row in rows], k=10, candidate_pool=100)
    report_rows: list[dict[str, Any]] = []
    by_type: dict[tuple[str, str], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        by_type[(str(row["type"]), str(row.get("temporal_tag", "not_temporal")))].append(index)
    for (question_type, temporal_tag), indices in sorted(by_type.items()):
        for method in METHODS:
            if question_type == "unanswerable":
                top_scores = [
                    float(rankings[method][index][0]["score"])
                    for index in indices
                    if rankings[method][index]
                ]
                report_rows.append(
                    {
                        "partition": partition,
                        "type": question_type,
                        "temporal_tag": temporal_tag,
                        "embedding_text": embedding_text,
                        "method": method,
                        "queries": len(indices),
                        "recall@1": None,
                        "recall@5": None,
                        "recall@10": None,
                        "mrr": None,
                        "full_coverage@10": None,
                        "top1_score_distribution": score_summary(top_scores),
                    }
                )
                continue

            recalls = {cutoff: [] for cutoff in (1, 5, 10)}
            reciprocal_ranks: list[float] = []
            full_coverage: list[float] = []
            for index in indices:
                expected_rules = [str(item) for item in rows[index].get("gold_rule_ids", [])]
                returned = [str(item["rule_id"]) for item in rankings[method][index]]
                for cutoff, cutoff_values in recalls.items():
                    cutoff_values.append(recall_at_k(returned, expected_rules, cutoff))
                reciprocal_ranks.append(mean_reciprocal_rank(returned, expected_rules))
                if question_type == "multi_rule":
                    expected_chunks = {str(item) for item in rows[index].get("gold_chunk_ids", [])}
                    returned_chunks = {
                        str(item["chunk_id"]) for item in rankings[method][index][:10]
                    }
                    full_coverage.append(float(expected_chunks <= returned_chunks))
            report_rows.append(
                {
                    "partition": partition,
                    "type": question_type,
                    "temporal_tag": temporal_tag,
                    "embedding_text": embedding_text,
                    "method": method,
                    "queries": len(indices),
                    **{
                        f"recall@{cutoff}": sum(values) / len(values) if values else 0.0
                        for cutoff, values in recalls.items()
                    },
                    "mrr": sum(reciprocal_ranks) / len(reciprocal_ranks)
                    if reciprocal_ranks
                    else 0.0,
                    "full_coverage@10": sum(full_coverage) / len(full_coverage)
                    if full_coverage
                    else None,
                    "top1_score_distribution": None,
                }
            )
    return report_rows


def render_markdown(results: list[dict[str, Any]]) -> str:
    lines = [
        "# Baseline retrieval results",
        "",
        "These are descriptive baselines, not a tuning loop. Do not tune against test_iid, shift_section, or shift_temporal.",
        "",
        "| Partition | Temporal tag | Type | Embedding text | Method | Queries | Recall@1 | Recall@5 | Recall@10 | MRR | Full coverage@10 | Unanswerable top-1 score distribution |",
        "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in results:
        full_coverage = format_metric(row["full_coverage@10"])
        lines.append(
            f"| {row['partition']} | {row['temporal_tag']} | {row['type']} | {row['embedding_text']} | {row['method']} | "
            f"{row['queries']} | {format_metric(row['recall@1'])} | {format_metric(row['recall@5'])} | "
            f"{format_metric(row['recall@10'])} | {format_metric(row['mrr'])} | {full_coverage} | "
            f"{row['top1_score_distribution'] or 'n/a'} |"
        )
    lines.extend([""])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qa-dir", type=Path, default=QA_DIR)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    args = parser.parse_args()
    results: list[dict[str, Any]] = []
    for partition in PARTITIONS:
        path = args.qa_dir / f"{partition}.jsonl"
        if not path.exists():
            raise SystemExit(f"Missing {path}; generate the QA dataset first.")
        rows = read_jsonl(path)
        for embedding_text in EMBEDDING_TEXTS:
            results.extend(
                evaluate_partition(
                    rows,
                    partition=partition,
                    embedding_text=embedding_text,
                )
            )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(render_markdown(results), encoding="utf-8", newline="\n")
    print(f"Wrote {args.report} ({len(results)} rows)")


if __name__ == "__main__":
    main()
