"""Recall and reciprocal-rank evaluation helpers."""

from __future__ import annotations

from collections.abc import Sequence


def recall_at_k(
    retrieved_rule_ids: Sequence[str],
    gold_rule_ids: Sequence[str],
    k: int,
) -> float:
    """Return the fraction of unique gold rules present in the first k results."""
    gold = set(gold_rule_ids)
    if not gold:
        return 0.0
    return len(set(retrieved_rule_ids[: max(k, 0)]) & gold) / len(gold)


def mean_reciprocal_rank(
    retrieved_rule_ids: Sequence[str],
    gold_rule_ids: Sequence[str],
) -> float:
    """Return reciprocal rank of the first gold rule, or zero if none is found."""
    gold = set(gold_rule_ids)
    if not gold:
        return 0.0
    for rank, rule_id in enumerate(retrieved_rule_ids, start=1):
        if rule_id in gold:
            return 1.0 / rank
    return 0.0
