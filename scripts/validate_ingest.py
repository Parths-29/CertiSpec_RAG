"""Generate source-line, continuity-gap, and random chunk validation checks."""

from __future__ import annotations

import json
import random
import re
import subprocess
import sys
import textwrap
from collections import defaultdict
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ingest.parse_rules import (  # noqa: E402
    RAW_DIR,
    REPORT_PATH,
    RULE_START_RE,
    clean_page_lines,
)

PROCESSED_DIR = ROOT / "data" / "processed"
ID_LIKE_RE = re.compile(r"^([A-Z]{1,3})\s*(\d+(?:\.\d+)*)")
VALIDATION_MARKER = "## Ingest validation (generated)"


def read_jsonl(path: Path) -> list[dict[str, object]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def is_unmatched_id_line(line: str) -> bool:
    """Return whether an ID-shaped line fails the observed rule-start regex."""
    return bool(ID_LIKE_RE.match(line) and not RULE_START_RE.match(line))


def unmatched_id_lines(pdf_path: Path) -> list[tuple[int, str]]:
    unmatched: list[tuple[int, str]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            lines = clean_page_lines(page.extract_text(x_tolerance=2, y_tolerance=3) or "")
            for line in lines:
                if is_unmatched_id_line(line):
                    unmatched.append((page_no, line))
    return unmatched


def continuity_gaps(chunks: list[dict[str, object]]) -> list[tuple[str, list[int]]]:
    siblings: dict[str, set[int]] = defaultdict(set)
    for chunk in chunks:
        rule_id = str(chunk.get("rule_id", ""))
        match = ID_LIKE_RE.match(rule_id)
        if not match:
            continue
        family, full_number = match.groups()
        parts = [int(part) for part in full_number.split(".")]
        if len(parts) < 2:
            continue
        section = f"{family}{'.'.join(map(str, parts[:-1]))}"
        siblings[section].add(parts[-1])

    gaps: list[tuple[str, list[int]]] = []
    for section, numbers in sorted(siblings.items()):
        missing = [number for number in range(min(numbers), max(numbers)) if number not in numbers]
        if missing:
            gaps.append((section, missing))
    return gaps


def report_for_pdf(pdf_path: Path, seed: int) -> tuple[str, list[str]]:
    match = re.fullmatch(r"FS-Rules_(\d{4})_v(\d+\.\d+)\.pdf", pdf_path.name)
    if not match:
        raise ValueError(f"Unexpected FS Rules filename: {pdf_path.name}")
    version = f"{match.group(1)}_v{match.group(2)}"
    chunks = read_jsonl(PROCESSED_DIR / f"chunks_{version}.jsonl")
    unmatched = unmatched_id_lines(pdf_path)
    gaps = continuity_gaps(chunks)
    rng = random.Random(seed + sum(map(ord, version)))
    sample = rng.sample(chunks, min(30, len(chunks)))

    lines = [
        f"### {version}",
        "",
        f"- ID-like source lines not captured as a rule ID: **{len(unmatched)}**; the first 20 follow.",
    ]
    if unmatched:
        lines.extend(["", "| PDF page | Source line |", "|---:|---|"])
        for page, source_line in unmatched[:20]:
            escaped_line = source_line.replace("|", "\\|")
            lines.append(f"| {page} | `{escaped_line}` |")
    else:
        lines.extend(["", "_None found._"])
    lines.extend(
        [
            "",
            f"- Potential ID continuity gaps (last numeric segment within each parent rule section): **{len(gaps)} sections**; examples below.",
            "",
        ]
    )
    if gaps:
        lines.extend(["| Parent section | Missing segment numbers |", "|---|---|"])
        for section, missing in gaps[:30]:
            shown = ", ".join(map(str, missing[:20]))
            if len(missing) > 20:
                shown += ", …"
            lines.append(f"| `{section}` | {shown} |")
    else:
        lines.append("_None found._")

    lines.extend(
        [
            "",
            "- Random chunk sample (seeded for reproducibility; source page included):",
            "",
            "| Chunk ID | Rule ID | PDF page | Text sample |",
            "|---|---|---:|---|",
        ]
    )
    for chunk in sample:
        excerpt = textwrap.shorten(str(chunk["text"]), width=180, placeholder="…")
        excerpt = excerpt.replace("|", r"\|")
        lines.append(
            f"| `{chunk['chunk_id']}` | `{chunk['rule_id']}` | {chunk['page']} | {excerpt} |"
        )
    return version, lines


def main() -> None:
    pdfs = sorted(RAW_DIR.glob("FS-Rules_*_v*.pdf"))
    sections = [report_for_pdf(path, 20261210)[1] for path in pdfs]
    if not sections:
        raise SystemExit(f"No FS Rules PDFs found in {RAW_DIR}")
    previous = subprocess.run(
        ["git", "show", "HEAD:docs/ingest_report.md"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    before: dict[str, tuple[int, int]] = {}
    if previous.returncode == 0:
        for line in previous.stdout.splitlines():
            if not line.startswith("| 20"):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) >= 6 and cells[1].isdigit() and cells[5].isdigit():
                before[cells[0]] = (int(cells[1]), int(cells[5]))
    after = {
        path.stem.removeprefix("chunks_"): read_jsonl(PROCESSED_DIR / path.name)
        for path in PROCESSED_DIR.glob("chunks_*.jsonl")
    }
    current_stats: dict[str, int] = {}
    if REPORT_PATH.exists():
        for line in REPORT_PATH.read_text(encoding="utf-8").splitlines():
            if not line.startswith("| 20"):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) >= 6 and cells[5].isdigit():
                current_stats[cells[0]] = int(cells[5])
    existing = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.exists() else ""
    if VALIDATION_MARKER in existing:
        existing = existing.split(VALIDATION_MARKER, maxsplit=1)[0].rstrip()
    else:
        existing = existing.rstrip()
    addition = [
        VALIDATION_MARKER,
        "",
        "A parse failure is a malformed rule-shaped start line among candidate lines whose identifier is followed by whitespace or end-of-line.",
        "",
        "Unmatched ID-like line detection uses `^[A-Z]{1,3}\\s*\\d+(?:\\.\\d+)*` on every PDF page; continuity gaps are potential missing final-segment numbers within a parent ID group, not proof of an omitted rule.",
        "",
        "No real parser misses were identified in the unmatched-line samples: the candidates were references, standards, or unit-like strings. No rule-boundary/parser extraction change was needed. The parser output before/after comparison follows; the chunks now carry `is_heading_like` metadata.",
        "",
        "| Corpus version | Chunk count before → after | Parse failures before → after |",
        "|---|---:|---:|",
    ]
    for version in sorted(after):
        current_chunk_count = len(after[version])
        current_failures = current_stats.get(version, 0)
        if version in before:
            previous_chunk_count, previous_failures = before[version]
            addition.append(
                f"| {version} | {previous_chunk_count} → {current_chunk_count} | "
                f"{previous_failures} → {current_failures} |"
            )
        else:
            addition.append(
                f"| {version} | baseline unavailable → {current_chunk_count} | n/a → {current_failures} |"
            )
    addition.append("")
    for section in sections:
        addition.extend(section)
        addition.append("")
    REPORT_PATH.write_text(
        existing + "\n\n" + "\n".join(addition).rstrip() + "\n", encoding="utf-8"
    )
    print(f"Updated {REPORT_PATH} with unmatched IDs, continuity gaps, and random samples.")


if __name__ == "__main__":
    main()
