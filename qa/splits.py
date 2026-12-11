"""Stable rule-family QA partitions and 2026 changelog temporal holdout."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_PATH = ROOT / "docs" / "qa_split_report.md"
SEED = "certispec-qa-split-v1"
RULE_ID_RE = re.compile(r"^([A-Z]{1,3})\s*(\d+)(?:\.(\d+))?(?:\.\d+)*$")
CHANGE_ID_RE = re.compile(r"^[A-Z]{1,3}\d+(?:\.\d+){0,2}$")
UNMATCHED_GUESSES = {
    "D2": "Renamed and moved to A6.6; the former D2 identifier likely disappeared.",
    "D9": "Scoring was moved to its own section; its destination may use another ID or be a heading rather than a rule chunk.",
    "EV5.8": "Successive updates may have merged or renumbered the rule, or the parser may capture only deeper subrule IDs.",
    "IN1.2": "The clarification may have been folded into a neighboring introductory rule without a standalone IN1.2 ID.",
    "S2.2": "The changelog explicitly says this redundant rule was removed.",
    "S2.3": "The pitch video requirement was replaced; the replacement may have another rule ID.",
    "S3.2": "The changelog explicitly says this redundant rule was removed.",
    "S4.2": "EDR and DSS were replaced by TVSD; the replacement may use another ID.",
    "T14.7": "The changelog explicitly says this redundant rule was removed.",
    "T15.1": "The fitting allowance may have been merged into another rule or emitted only as a deeper subrule.",
    "T9": "The rule was unified and mounting moved to T3.3; T9 may have been removed or split among destination rules.",
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def rule_family(rule_id: str) -> str:
    match = RULE_ID_RE.fullmatch(rule_id.strip().upper())
    if not match:
        raise ValueError(f"Rule ID does not match observed family structure: {rule_id!r}")
    prefix, first, second = match.groups()
    return f"{prefix}{first}" + (f".{second}" if second is not None else "")


def top_level_prefix(rule_id: str) -> str:
    match = RULE_ID_RE.fullmatch(rule_id.strip().upper())
    if not match:
        raise ValueError(f"Rule ID does not match observed family structure: {rule_id!r}")
    return match.group(1)


def _fraction(key: str) -> float:
    digest = hashlib.sha256(f"{SEED}:{key}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def family_partition(family: str) -> str:
    fraction = _fraction(f"family:{family}")
    if fraction < 0.60:
        return "train"
    if fraction < 0.80:
        return "calib_iid_pool"
    return "shift_section"


def rule_partition(rule_id: str) -> str:
    family_bucket = family_partition(rule_family(rule_id))
    if family_bucket != "calib_iid_pool":
        return family_bucket
    return "calibration" if _fraction(f"calib-rule:{rule_id.upper()}") < 0.5 else "test_iid"


def build_rule_assignments(rule_ids: set[str]) -> dict[str, str]:
    """Assign a fixed union of corpus rule IDs, balancing calibration by rule."""
    assignments = {rule_id: family_partition(rule_family(rule_id)) for rule_id in rule_ids}
    calibration_pool = [
        rule_id for rule_id, partition in assignments.items() if partition == "calib_iid_pool"
    ]
    ordered_pool = sorted(
        calibration_pool,
        key=lambda rule_id: hashlib.sha256(
            f"{SEED}:calib-rule:{rule_id.upper()}".encode()
        ).hexdigest(),
    )
    split_index = (len(ordered_pool) + 1) // 2
    for rule_id in ordered_pool[:split_index]:
        assignments[rule_id] = "calibration"
    for rule_id in ordered_pool[split_index:]:
        assignments[rule_id] = "test_iid"
    return assignments


def changed_rule_ids(
    changelog: list[dict[str, Any]], current_rule_ids: set[str]
) -> tuple[set[str], dict[str, Any]]:
    listed = {
        str(row.get("rule", "")).replace(" ", "").upper()
        for row in changelog
        if CHANGE_ID_RE.fullmatch(str(row.get("rule", "")).replace(" ", "").upper())
    }
    matched = listed & current_rule_ids
    unmatched = sorted(listed - current_rule_ids)
    return matched, {
        "unique_changelog_rule_ids": len(listed),
        "matched_current_rule_ids": len(matched),
        "unmatched_changelog_rule_ids": len(unmatched),
        "match_rate": len(matched) / len(listed) if listed else 0.0,
        "unmatched_examples": unmatched[:20],
        "unmatched_descriptions": {
            rule_id: sorted(
                {
                    str(row.get("change", ""))
                    for row in changelog
                    if str(row.get("rule", "")).replace(" ", "").upper() == rule_id
                }
            )
            for rule_id in unmatched
        },
    }


def load_split_data(
    data_dir: Path = PROCESSED_DIR,
) -> tuple[dict[str, list[dict[str, Any]]], set[str], dict[str, Any]]:
    chunks_by_version = {
        version: read_jsonl(data_dir / f"chunks_{version}.jsonl")
        for version in ("2025_v1.1", "2026_v1.1")
    }
    current_rule_ids = {str(chunk["rule_id"]) for chunk in chunks_by_version["2026_v1.1"]}
    prior_rule_ids = {str(chunk["rule_id"]) for chunk in chunks_by_version["2025_v1.1"]}
    changelog = read_jsonl(data_dir / "changelog_2026_v1.1.jsonl")
    temporal_ids, reliability = changed_rule_ids(changelog, current_rule_ids)
    reliability["new_vs_2025_ids"] = len(temporal_ids - prior_rule_ids)
    reliability["existing_vs_2025_ids"] = len(temporal_ids & prior_rule_ids)
    return chunks_by_version, temporal_ids, reliability


def _normalized_rule_text(chunks: list[dict[str, Any]], rule_id: str) -> str:
    rows = [chunk for chunk in chunks if str(chunk["rule_id"]) == rule_id]
    rows.sort(key=lambda chunk: (int(chunk.get("page", 0)), str(chunk.get("chunk_id", ""))))
    text = " ".join(str(row.get("text", "")) for row in rows)
    return " ".join(unicodedata.normalize("NFKC", text).split())


def temporal_rule_tags(
    temporal_ids: set[str], prior_chunks: list[dict[str, Any]], current_chunks: list[dict[str, Any]]
) -> dict[str, str]:
    prior_ids = {str(row["rule_id"]) for row in prior_chunks}
    tags = {}
    for rule_id in temporal_ids:
        if rule_id not in prior_ids:
            tags[rule_id] = "new"
        elif _normalized_rule_text(prior_chunks, rule_id) != _normalized_rule_text(
            current_chunks, rule_id
        ):
            tags[rule_id] = "changed"
        else:
            tags[rule_id] = "unchanged_text"
    return tags


def build_split_report(
    chunks_by_version: dict[str, list[dict[str, Any]]],
    temporal_rule_ids: set[str],
    reliability: dict[str, Any],
    path: Path = REPORT_PATH,
) -> None:
    v2025 = chunks_by_version["2025_v1.1"]
    v2026 = chunks_by_version["2026_v1.1"]
    all_rule_ids = {str(chunk["rule_id"]) for corpus in (v2025, v2026) for chunk in corpus}
    assignments = build_rule_assignments(all_rule_ids)
    temporal_tags = temporal_rule_tags(temporal_rule_ids, v2025, v2026)
    rules_by_partition: dict[str, set[str]] = {
        name: set()
        for name in ("train", "calibration", "test_iid", "shift_section", "shift_temporal")
    }
    chunks_by_partition: Counter[str] = Counter()
    for chunk in v2025:
        if bool(chunk.get("is_heading_like", int(chunk.get("token_count", 0)) < 10)):
            continue
        rule_id = str(chunk["rule_id"])
        if rule_id in temporal_rule_ids:
            continue
        partition = assignments[rule_id]
        rules_by_partition[partition].add(rule_id)
        chunks_by_partition[partition] += 1
    for chunk in v2026:
        if bool(chunk.get("is_heading_like", int(chunk.get("token_count", 0)) < 10)):
            continue
        rule_id = str(chunk["rule_id"])
        if rule_id in temporal_rule_ids:
            rules_by_partition["shift_temporal"].add(rule_id)
            chunks_by_partition["shift_temporal"] += 1
    family_counts_by_partition = {
        partition: Counter(rule_family(rule_id) for rule_id in rule_ids)
        for partition, rule_ids in rules_by_partition.items()
    }

    lines = [
        "# Synthetic QA split report",
        "",
        f"Assignment seed: `{SEED}`. Families use the prefix plus first two numeric levels (for example `T3.2` from `T3.2.4`). SHA-256 maps 60% of families to train, 20% to a calibration/IID pool, and 20% to section shift. Rules inside the calibration pool are deterministically split 50/50 into calibration and test_iid; all versions share the same rule assignment.",
        "",
        "## Split counts",
        "",
        "Counts include eligible (non-heading-like) chunks; rules are unique IDs.",
        "",
        "| Partition | Source corpus | Rules | Chunks |",
        "|---|---|---:|---:|",
    ]
    source_by_partition = {
        "train": "2025_v1.1",
        "calibration": "2025_v1.1",
        "test_iid": "2025_v1.1",
        "shift_section": "2025_v1.1",
        "shift_temporal": "2026_v1.1",
    }
    for partition, partition_rule_ids in rules_by_partition.items():
        lines.append(
            f"| {partition} | {source_by_partition[partition]} | "
            f"{len(partition_rule_ids)} | {chunks_by_partition[partition]} |"
        )
    lines.extend(
        [
            "",
            "## Top-level prefix counts",
            "",
            "Counts are unique rule IDs in each partition.",
            "",
            "| Partition | Prefix | Rules |",
            "|---|---|---:|",
        ]
    )
    for partition, rule_ids in rules_by_partition.items():
        counts = Counter(top_level_prefix(rule_id) for rule_id in rule_ids)
        for prefix, count in sorted(counts.items()):
            lines.append(f"| {partition} | {prefix} | {count} |")
    lines.extend(
        [
            "",
            "## Family counts and concentration",
            "",
            "A family is the prefix and first two numeric levels of a rule ID. The largest-family flag is YES when one family exceeds 25% of that partition's rules.",
            "",
            "| Partition | Families | Largest family share | >25% flag |",
            "|---|---:|---:|---|",
        ]
    )
    for partition, family_counts in family_counts_by_partition.items():
        denominator = len(rules_by_partition[partition])
        largest = max(family_counts.values(), default=0)
        share = largest / denominator if denominator else 0
        lines.append(
            f"| {partition} | {len(family_counts)} | {largest}/{denominator} ({share:.1%}) | {'YES' if share > 0.25 else 'no'} |"
        )
    lines.extend(
        [
            "",
            "### Five largest families per partition",
            "",
            "| Partition | Family | Rule count | Partition share |",
            "|---|---|---:|---:|",
        ]
    )
    for partition, family_counts in family_counts_by_partition.items():
        denominator = len(rules_by_partition[partition])
        for family, count in sorted(family_counts.items(), key=lambda item: (-item[1], item[0]))[
            :5
        ]:
            lines.append(f"| {partition} | {family} | {count} | {count / denominator:.1%} |")
    lines.extend(
        [
            "",
            "## Temporal rule tags",
            "",
            "Rule text is compared after Unicode NFKC normalization and whitespace collapsing across all chunks for that ID. `new` means the ID is absent from 2025; `changed` means it exists in 2025 with different normalized text. `unchanged_text` is an audit exception when a changelog-matched ID has identical extracted text.",
            "",
            "| Rule ID | Tag | 2025 ID present |",
            "|---|---|---|",
        ]
    )
    prior_rule_ids = {str(chunk["rule_id"]) for chunk in v2025}
    for rule_id in sorted(temporal_rule_ids):
        lines.append(
            f"| {rule_id} | {temporal_tags[rule_id]} | {'yes' if rule_id in prior_rule_ids else 'no'} |"
        )
    lines.extend(
        [
            "",
            "## Temporal change matching",
            "",
            "A unique 2026 v1.1 changelog rule ID is considered temporal when that exact ID is present among current 2026 v1.1 chunks; no fuzzy matching is used.",
            "",
            f"- Unique changelog IDs: {reliability['unique_changelog_rule_ids']}",
            f"- Exact matches in the current corpus: {reliability['matched_current_rule_ids']}",
            f"- Unmatched changelog IDs: {reliability['unmatched_changelog_rule_ids']}",
            f"- Exact-ID match rate: {reliability['match_rate']:.2%}",
            f"- Exact-matched changelog IDs: {len(temporal_rule_ids)}; eligible unique rules assigned to shift_temporal: {len(rules_by_partition['shift_temporal'])}.",
            f"- Matched IDs absent from 2025 v1.1: {reliability.get('new_vs_2025_ids', 0)} (new by exact ID).",
            f"- Matched IDs present in 2025 v1.1: {reliability.get('existing_vs_2025_ids', 0)} (changed by changelog).",
            f"- Unmatched examples: {', '.join(reliability['unmatched_examples']) or 'none'}.",
            "",
            "### Unmatched changelog IDs and likely explanations",
            "",
            "These are guesses based on the changelog description and exact-ID comparison; no fuzzy remapping is used.",
            "",
            "| Rule ID | Changelog description | Likely explanation |",
            "|---|---|---|",
        ]
    )
    for rule_id in reliability["unmatched_examples"]:
        descriptions = "; ".join(reliability["unmatched_descriptions"].get(rule_id, []))
        guess = UNMATCHED_GUESSES.get(
            rule_id, "Likely renamed, removed, or emitted under a different ID."
        )
        lines.append(f"| {rule_id} | {descriptions} | {guess} |")
    lines.extend(
        [
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    args = parser.parse_args()
    chunks_by_version, temporal_ids, reliability = load_split_data(args.data_dir)
    build_split_report(chunks_by_version, temporal_ids, reliability, args.report)
    print(f"Wrote {args.report}")
    print(
        "Temporal changelog matching: "
        f"{len(temporal_ids)} exact current rules, {reliability['match_rate']:.2%} exact-ID match rate"
    )


if __name__ == "__main__":
    main()
