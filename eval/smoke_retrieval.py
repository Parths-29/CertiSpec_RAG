"""Run a retrieval smoke test, not a benchmark, on each rule's first sentence."""

from __future__ import annotations

import argparse
import re

from retrieval.hybrid import HybridRetriever, is_retrieval_eligible, read_chunks


def first_sentence(text: str) -> str:
    match = re.search(r"(?<=[.!?])\s+", text)
    return text[: match.start() + 1].strip() if match else text.strip()


def metrics(expected_ids: list[str], retrieved: list[list[dict[str, object]]]) -> dict[str, float]:
    values: dict[str, float] = {}
    for cutoff in (1, 5, 10):
        hits = sum(
            any(str(item["rule_id"]) == expected for item in ranked[:cutoff])
            for expected, ranked in zip(expected_ids, retrieved, strict=True)
        )
        values[f"recall@{cutoff}"] = hits / len(expected_ids) if expected_ids else 0.0
    reciprocal_ranks = []
    for expected, ranked in zip(expected_ids, retrieved, strict=True):
        rank = next(
            (index for index, item in enumerate(ranked, start=1) if item["rule_id"] == expected),
            None,
        )
        reciprocal_ranks.append(1 / rank if rank else 0.0)
    values["mrr"] = sum(reciprocal_ranks) / len(reciprocal_ranks) if reciprocal_ranks else 0.0
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--embedding-text", choices=("plain", "augmented", "both"), default="both")
    args = parser.parse_args()

    chunks = read_chunks(args.version)
    first_chunk_by_rule: dict[str, dict[str, object]] = {}
    for chunk in chunks:
        if not is_retrieval_eligible(chunk):
            continue
        rule_id = str(chunk["rule_id"])
        first_chunk_by_rule.setdefault(rule_id, chunk)

    expected_ids = list(first_chunk_by_rule)
    queries = [
        first_sentence(str(first_chunk_by_rule[rule_id]["text"])) for rule_id in expected_ids
    ]
    modes = ("plain", "augmented") if args.embedding_text == "both" else (args.embedding_text,)
    table: list[tuple[str, str, dict[str, float]]] = []
    for mode in modes:
        retriever = HybridRetriever.from_version(args.version, embedding_mode=mode)
        ranked = retriever.rank_many(queries, k=10, candidate_pool=100, show_progress=True)
        for retrieval_type in ("dense", "bm25", "fused"):
            table.append((mode, retrieval_type, metrics(expected_ids, ranked[retrieval_type])))

    print("SMOKE TEST (not a benchmark)")
    print(f"Version: {args.version}; eligible rules: {len(expected_ids)}")
    print("| Embedding text | Method | Recall@1 | Recall@5 | Recall@10 | MRR |")
    print("|---|---|---:|---:|---:|---:|")
    for mode, method, result in table:
        print(
            f"| {mode} | {method} | {result['recall@1']:.4f} | {result['recall@5']:.4f} | "
            f"{result['recall@10']:.4f} | {result['mrr']:.4f} |"
        )


if __name__ == "__main__":
    main()
