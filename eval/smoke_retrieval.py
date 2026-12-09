"""Run a retrieval smoke test, not a benchmark, on each rule's first sentence."""

from __future__ import annotations

import argparse
import re

from retrieval.hybrid import HybridRetriever, read_chunks


def first_sentence(text: str) -> str:
    match = re.search(r"(?<=[.!?])\s+", text)
    return text[: match.start() + 1].strip() if match else text.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()

    chunks = read_chunks(args.version)
    first_chunk_by_rule: dict[str, dict[str, object]] = {}
    for chunk in chunks:
        rule_id = str(chunk["rule_id"])
        first_chunk_by_rule.setdefault(rule_id, chunk)

    expected_ids = list(first_chunk_by_rule)
    queries = [
        first_sentence(str(first_chunk_by_rule[rule_id]["text"])) for rule_id in expected_ids
    ]
    retriever = HybridRetriever.from_version(args.version)
    ranked = retriever.search_many(queries, k=args.k, show_progress=True)

    misses: list[tuple[str, list[str]]] = []
    for expected, results in zip(expected_ids, ranked, strict=True):
        returned = [str(result["rule_id"]) for result in results]
        if expected not in returned:
            misses.append((expected, returned))

    passed = len(expected_ids) - len(misses)
    print(
        f"SMOKE TEST (not a benchmark): {passed}/{len(expected_ids)} rules retrieved in top {args.k}."
    )
    if misses:
        print("Misses (first 25):")
        for expected, returned in misses[:25]:
            print(f"  expected {expected}; retrieved {', '.join(returned)}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
