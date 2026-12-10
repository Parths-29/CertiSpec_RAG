"""Parse Formula Student Rules PDFs into rule-aligned JSONL chunks and changelog rows."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import combinations
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_PATH = ROOT / "docs" / "ingest_report.md"
PREFIX = r"(?:DC|CV|EV|IN|A|T|S|D)"
RULE_ID_PATTERN = rf"{PREFIX}\s*\d+(?:\.\d+){{0,2}}"
RULE_START_RE = re.compile(rf"^\s*(?P<rule_id>{RULE_ID_PATTERN})(?=\s|$)\s*(?P<body>.*)$")
RULE_CANDIDATE_RE = re.compile(rf"^\s*{PREFIX}\s*\d+(?:\.\d+)*(?=\s|$)")
CHANGELOG_ROW_RE = re.compile(
    rf"^\s*(?P<rule>{RULE_ID_PATTERN}|{PREFIX})\s+" r"(?P<version>\d+\.\d+)\s+(?P<change>.*)$"
)
CHAPTER_RE = re.compile(r"^\s*(?P<code>DC|CV|EV|IN|A|T|S|D)\s+(?P<title>[A-Za-z].*)$")
TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
HEADER_RE = re.compile(r"^Formula\s*Student\s*Rules\s*\d{4}(?:\s*Version:.*)?$", re.IGNORECASE)
PAGE_NUMBER_RE = re.compile(r"^(?:\d+|\d+\s*of\s*\d+|\d+of\d+)$", re.IGNORECASE)


def normalize_rule_id(value: str) -> str:
    return re.sub(r"\s+", "", value).upper()


def clean_page_lines(page_text: str) -> list[str]:
    """Remove repeated PDF headers, footers and page labels, keeping rule text."""
    result: list[str] = []
    for raw_line in page_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line or HEADER_RE.fullmatch(line) or PAGE_NUMBER_RE.fullmatch(line):
            continue
        if re.fullmatch(
            r"Formula\s*Student\s*Rules\s*\d{4}.*\b\d+\s*of\s*\d+\s*", line, re.IGNORECASE
        ):
            continue
        line = re.sub(r"^[\u2022\u25aa\u2023\ufffd]+\s*", "", line).strip()
        if line:
            result.append(line)
    return result


def token_count(text: str) -> int:
    """Count stable lexical tokens (word runs and punctuation marks)."""
    return len(TOKEN_RE.findall(text))


def split_text(text: str, max_tokens: int = 300) -> list[str]:
    matches = list(TOKEN_RE.finditer(text))
    if not matches:
        return []
    segments: list[str] = []
    for start in range(0, len(matches), max_tokens):
        stop = min(start + max_tokens, len(matches))
        segments.append(text[matches[start].start() : matches[stop - 1].end()].strip())
    return segments


def _join_wrapped_lines(lines: Iterable[str]) -> str:
    joined = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if joined.endswith("-") and line[:1].islower():
            joined = joined[:-1] + line
        elif joined:
            joined += " " + line
        else:
            joined = line
    return re.sub(r"\s+", " ", joined).strip()


def _make_chunks(
    rule: dict[str, object], corpus_version: str, occurrence: int = 1
) -> list[dict[str, object]]:
    text = _join_wrapped_lines(rule["lines"])
    segments = split_text(text)
    chunks: list[dict[str, object]] = []
    for index, segment in enumerate(segments, start=1):
        chunk_id = f"{corpus_version}:{rule['rule_id']}"
        if occurrence > 1:
            chunk_id += f":occ{occurrence}"
        if len(segments) > 1:
            chunk_id += f":{index}"
        chunks.append(
            {
                "chunk_id": chunk_id,
                "rule_id": rule["rule_id"],
                "corpus_version": corpus_version,
                "section_path": rule["section_path"],
                "page": rule["page"],
                "text": segment,
                "token_count": token_count(segment),
                "is_heading_like": token_count(segment) < 10,
            }
        )
    return chunks


def parse_rules_from_pages(
    pages: Sequence[str], corpus_version: str
) -> tuple[list[dict[str, object]], dict[str, int]]:
    """Parse already-extracted page text; kept separate for synthetic unit tests."""
    chunks: list[dict[str, object]] = []
    stats = {"rule_id_candidates": 0, "rule_id_matches": 0, "parse_failures": 0}
    current_rule: dict[str, object] | None = None
    section_root = ""
    section_title_by_depth: dict[int, str] = {}
    occurrence_counts: Counter[str] = Counter()
    started = False

    def flush() -> None:
        nonlocal current_rule
        if current_rule is not None:
            rule_id = str(current_rule["rule_id"])
            occurrence_counts[rule_id] += 1
            chunks.extend(_make_chunks(current_rule, corpus_version, occurrence_counts[rule_id]))
            current_rule = None

    for page_number, page_text in enumerate(pages, start=1):
        lines = clean_page_lines(page_text)
        if not started and not any(
            line.strip().upper() == "A ADMINISTRATIVE REGULATIONS" for line in lines
        ):
            continue
        started = True

        for line in lines:
            chapter = CHAPTER_RE.match(line)
            if chapter and (chapter.group("title").isupper() or chapter.group("code") != "A"):
                flush()
                section_root = f"{chapter.group('code')} {chapter.group('title')}".strip()
                section_title_by_depth.clear()
                continue

            candidate = RULE_CANDIDATE_RE.match(line)
            match = RULE_START_RE.match(line)
            if candidate:
                stats["rule_id_candidates"] += 1
                if match:
                    stats["rule_id_matches"] += 1
                else:
                    stats["parse_failures"] += 1

            if match:
                rule_id = normalize_rule_id(match.group("rule_id"))
                depth = rule_id.count(".") + 1
                body = match.group("body").strip()
                if depth < 3:
                    flush()
                    section_title_by_depth = {
                        level: title
                        for level, title in section_title_by_depth.items()
                        if level < depth
                    }
                    title = f"{rule_id} {body}".strip()
                    section_title_by_depth[depth] = title
                    continue

                flush()
                section_path = ([section_root] if section_root else []) + [
                    section_title_by_depth[level] for level in sorted(section_title_by_depth)
                ]
                current_rule = {
                    "rule_id": rule_id,
                    "section_path": section_path,
                    "page": page_number,
                    "lines": [body] if body else [],
                }
                continue

            if current_rule is not None:
                current_rule["lines"].append(line)

    flush()
    return chunks, stats


def parse_changelog_lines(
    lines: Sequence[str], corpus_version: str, page_number: int = 1
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    current: dict[str, object] | None = None

    def flush() -> None:
        nonlocal current
        if current is not None:
            current["change"] = _join_wrapped_lines([str(current["change"])])
            rows.append(current)
            current = None

    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        match = CHANGELOG_ROW_RE.match(line)
        if match:
            flush()
            current = {
                "rule": normalize_rule_id(match.group("rule")),
                "version": match.group("version"),
                "change": match.group("change").strip(),
                "corpus_version": corpus_version,
                "page": page_number,
            }
        elif current and line and line.lower() not in {"rule version change", "changelog"}:
            current["change"] = _join_wrapped_lines([str(current["change"]), line])
    flush()
    return rows


def parse_changelog_from_pages(
    pages: Sequence[str], corpus_version: str
) -> list[dict[str, object]]:
    start = next((i for i, text in enumerate(pages) if "CHANGELOG" in text.upper()), None)
    if start is None:
        return []
    end = len(pages)
    for i in range(start + 1, len(pages)):
        if "ABBREVIATIONS" in pages[i].upper() or "ADMINISTRATIVE REGULATIONS" in pages[i].upper():
            end = i
            break
    rows: list[dict[str, object]] = []
    for i in range(start, end):
        rows.extend(parse_changelog_lines(clean_page_lines(pages[i]), corpus_version, i + 1))
    return rows


def _percentile(values: Sequence[int], percentile: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _write_jsonl(path: Path, records: Sequence[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def parse_pdf(
    path: Path,
) -> tuple[str, list[dict[str, object]], list[dict[str, object]], dict[str, int]]:
    match = re.fullmatch(r"FS-Rules_(\d{4})_v(\d+\.\d+)\.pdf", path.name)
    if not match:
        raise ValueError(f"Unexpected FS Rules filename: {path.name}")
    corpus_version = f"{match.group(1)}_v{match.group(2)}"
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        pages = [page.extract_text(x_tolerance=2, y_tolerance=3) or "" for page in pdf.pages]
    chunks, stats = parse_rules_from_pages(pages, corpus_version)
    changelog = parse_changelog_from_pages(pages, corpus_version)
    return corpus_version, chunks, changelog, stats


def _format_ids(rule_ids: Sequence[str], width: int = 12) -> str:
    if not rule_ids:
        return "_none_"
    groups = [rule_ids[i : i + width] for i in range(0, len(rule_ids), width)]
    return "\n".join("`" + "`, `".join(group) + "`" for group in groups)


def generate_report(results: Sequence[dict[str, object]], path: Path = REPORT_PATH) -> None:
    by_version = {str(result["version"]): result for result in results}
    output = [
        "# Ingest quality report",
        "",
        "Generated by `python -m ingest.parse_rules` from the locally downloaded FS Rules PDFs using PDFPlumber.",
        "",
        "## Observed rule-ID pattern and parser success",
        "",
        "Observed body clause examples include `A1.1.1`; the changelog also shows IDs such as `EV6.3.2` and `D1.1.10`. Section headings appear at shallower levels such as `A1` and `A1.1`. The anchored parser pattern is:",
        "",
        "```regex",
        r"^\s*(?P<rule_id>(?:DC|CV|EV|IN|A|T|S|D)\s*\d+(?:\.\d+){0,2})(?=\s|$)\s*(?P<body>.*)$",
        "```",
        "",
        "IDs are whitespace-normalized (for example A 1.1.1 becomes A1.1.1). Parse failure rate is malformed rule-shaped start lines divided by candidate lines whose identifier is followed by whitespace or end-of-line. Numbered changelog entries and punctuation-ended rule citations are excluded. token_count uses a deterministic lexical tokenizer that counts word runs and punctuation marks.",
        "",
        "## Per-version summary",
        "",
        "| Corpus version | Chunks | Unique rule IDs | Changelog rows | Candidate IDs | Parse failures | Parse failure rate | Missing-ID chunks | Heading-like (<10 tokens) | Tokens min / median / p95 / max |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for version in sorted(by_version):
        result = by_version[version]
        stats = result["stats"]
        counts = [int(chunk["token_count"]) for chunk in result["chunks"]]
        candidate_count = int(stats["rule_id_candidates"])
        failure_count = int(stats["parse_failures"])
        rate = failure_count / candidate_count if candidate_count else 0.0
        missing_id_chunks = sum(not chunk.get("rule_id") for chunk in result["chunks"])
        heading_like_chunks = sum(bool(chunk.get("is_heading_like")) for chunk in result["chunks"])
        output.append(
            f"| {version} | {len(result['chunks'])} | {len(result['rule_ids'])} | "
            f"{len(result['changelog'])} | {candidate_count} | {failure_count} | "
            f"{rate:.2%} | {missing_id_chunks} | {heading_like_chunks} | "
            f"{min(counts, default=0)} / {int(median(counts)) if counts else 0} / "
            f"{_percentile(counts, 0.95)} / {max(counts, default=0)} |"
        )
        bins = Counter(
            "1-50"
            if count <= 50
            else "51-100"
            if count <= 100
            else "101-200"
            if count <= 200
            else "201-300"
            for count in counts
        )
        output.extend(
            [
                "",
                f"### {version} token-length distribution",
                "",
                "| Token count | Chunks |",
                "|---|---:|",
            ]
        )
        for bucket in ("1-50", "51-100", "101-200", "201-300"):
            output.append(f"| {bucket} | {bins[bucket]} |")
        output.extend(
            ["", f"### Rule IDs found in {version}", "", _format_ids(result["rule_ids"]), ""]
        )

    output.extend(["## Rule-ID differences between versions", ""])
    for left, right in combinations(sorted(by_version), 2):
        left_ids = set(by_version[left]["rule_ids"])
        right_ids = set(by_version[right]["rule_ids"])
        left_only = sorted(left_ids - right_ids)
        right_only = sorted(right_ids - left_ids)
        output.append(f"### {left} vs {right}")
        output.append("")
        output.append(
            f"- Present only in {left}: {len(left_only)}; examples: {', '.join(left_only[:20]) or 'none'}"
        )
        output.append(
            f"- Present only in {right}: {len(right_only)}; examples: {', '.join(right_only[:20]) or 'none'}"
        )
        output.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(output).rstrip() + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    args = parser.parse_args()
    pdfs = sorted(args.input_dir.glob("FS-Rules_*_v*.pdf"))
    if not pdfs:
        parser.error(f"No FS-Rules PDFs found under {args.input_dir}")

    results: list[dict[str, object]] = []
    for pdf in pdfs:
        version, chunks, changelog, stats = parse_pdf(pdf)
        _write_jsonl(args.output_dir / f"chunks_{version}.jsonl", chunks)
        _write_jsonl(args.output_dir / f"changelog_{version}.jsonl", changelog)
        result = {
            "version": version,
            "chunks": chunks,
            "changelog": changelog,
            "stats": stats,
            "rule_ids": sorted({str(chunk["rule_id"]) for chunk in chunks}),
        }
        results.append(result)
        candidate_count = stats["rule_id_candidates"]
        rate = stats["parse_failures"] / candidate_count if candidate_count else 0.0
        print(
            f"{version}: {len(chunks)} chunks, {len(result['rule_ids'])} rule IDs, "
            f"{len(changelog)} changelog rows, ID parse failures {stats['parse_failures']}/"
            f"{candidate_count} ({rate:.2%})"
        )
    generate_report(results, args.report)
    print(f"Wrote report: {args.report}")


if __name__ == "__main__":
    main()
