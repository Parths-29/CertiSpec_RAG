"""Synthetic unit tests for PDF parsing, BM25, RRF and retrieval metrics."""

from eval.metrics import mean_reciprocal_rank, recall_at_k
from eval.smoke_retrieval import metrics as smoke_metrics
from ingest.parse_rules import (
    CHANGELOG_ROW_RE,
    RULE_CANDIDATE_RE,
    RULE_START_RE,
    clean_page_lines,
    parse_changelog_lines,
    parse_rules_from_pages,
    token_count,
)
from qa.splits import (
    build_rule_assignments,
    changed_rule_ids,
    family_partition,
    rule_family,
    rule_partition,
)
from retrieval.hybrid import (
    BM25Index,
    HybridRetriever,
    embedding_text,
    is_qa_eligible,
    is_retrieval_eligible,
    reciprocal_rank_fusion,
)
from scripts.validate_ingest import continuity_gaps, is_unmatched_id_line


def test_observed_rule_id_patterns_match_and_normalize() -> None:
    observed_rule = RULE_START_RE.match("A1.1.1 The clause applies.")
    observed_changelog_rule = CHANGELOG_ROW_RE.match("EV6.3.2 1.1 Clarified rule")

    assert observed_rule is not None
    assert observed_rule.group("rule_id") == "A1.1.1"
    assert observed_changelog_rule is not None
    assert observed_changelog_rule.group("rule") == "EV6.3.2"
    assert not RULE_CANDIDATE_RE.match("T3.2.8. cited at the start of a sentence")


def test_header_footer_and_page_numbers_are_removed() -> None:
    lines = clean_page_lines(
        "FormulaStudentRules2026\n"
        "A1.1.1 A real rule.\n"
        "Formula Student Rules 2026 Version: 1.1 10 of 135\n"
        "10 of 135\n"
    )

    assert lines == ["A1.1.1 A real rule."]


def test_rule_parser_tracks_sections_and_boundaries() -> None:
    pages = [
        "Cover page and table of contents",
        (
            "A ADMINISTRATIVE REGULATIONS\n"
            "Formula Student Rules 2026 Version: 1.1 9 of 135\n"
            "A1 COMPETITION OVERVIEW\n"
            "A1.1 Competition Objective\n"
            "A1.1.1 A short requirement applies.\n"
            "Additional explanation.\n"
            "A1.1.2 A second requirement applies.\n"
            "9 of 135"
        ),
    ]

    chunks, stats = parse_rules_from_pages(pages, "2026_v1.1")

    assert [chunk["rule_id"] for chunk in chunks] == ["A1.1.1", "A1.1.2"]
    assert chunks[0]["page"] == 2
    assert chunks[0]["section_path"] == [
        "A ADMINISTRATIVE REGULATIONS",
        "A1 COMPETITION OVERVIEW",
        "A1.1 Competition Objective",
    ]
    assert chunks[0]["text"] == "A short requirement applies. Additional explanation."
    assert chunks[0]["is_heading_like"]
    assert stats["rule_id_candidates"] == 4
    assert stats["parse_failures"] == 0


def test_long_rule_chunks_are_limited_and_indexed() -> None:
    text = " ".join(f"token{index}" for index in range(601))
    chunks, _ = parse_rules_from_pages(
        ["A ADMINISTRATIVE REGULATIONS\nA1.1.1 " + text],
        "2026_v1.1",
    )

    assert len(chunks) == 3
    assert [chunk["chunk_id"] for chunk in chunks] == [
        "2026_v1.1:A1.1.1:1",
        "2026_v1.1:A1.1.1:2",
        "2026_v1.1:A1.1.1:3",
    ]
    assert all(chunk["token_count"] <= 300 for chunk in chunks)
    assert sum(chunk["token_count"] for chunk in chunks) == token_count(text)


def test_repeated_rule_ids_get_unique_chunk_ids() -> None:
    pages = [
        (
            "A ADMINISTRATIVE REGULATIONS\n"
            "A1 COMPETITION OVERVIEW\n"
            "A1.1.1 First occurrence.\n"
            "A1.1.1 Repeated appendix occurrence."
        )
    ]

    chunks, _ = parse_rules_from_pages(pages, "2026_v1.1")

    assert [chunk["chunk_id"] for chunk in chunks] == [
        "2026_v1.1:A1.1.1",
        "2026_v1.1:A1.1.1:occ2",
    ]


def test_changelog_rows_keep_rule_version_change_and_wrapped_text() -> None:
    rows = parse_changelog_lines(
        [
            "CHANGELOG",
            "Rule Version Change",
            "A1.1.1 1.0 Added a useful clarification",
            "which continues on the next line",
            "D 1.0 Restructured the dynamic disciplines chapter",
        ],
        "2026_v1.0",
        page_number=3,
    )

    assert rows == [
        {
            "rule": "A1.1.1",
            "version": "1.0",
            "change": "Added a useful clarification which continues on the next line",
            "corpus_version": "2026_v1.0",
            "page": 3,
        },
        {
            "rule": "D",
            "version": "1.0",
            "change": "Restructured the dynamic disciplines chapter",
            "corpus_version": "2026_v1.0",
            "page": 3,
        },
    ]


def test_bm25_ranks_the_matching_synthetic_chunk_first() -> None:
    index = BM25Index(
        [
            "minimum ground clearance of the vehicle",
            "battery shutdown circuit and insulation",
        ]
    )

    assert index.rank("minimum ground clearance", 1) == [0]


def test_rrf_and_metrics_use_relevant_rule_ranks() -> None:
    fused = reciprocal_rank_fusion([[2, 1], [1, 2]])

    assert fused[0][0] in {1, 2}
    assert fused[0][1] == fused[1][1]
    assert round(recall_at_k(["R2", "R1"], ["R1", "R2"], 1), 3) == 0.5
    assert mean_reciprocal_rank(["R2", "R1"], ["R1"]) == 0.5


def test_heading_like_chunks_are_excluded_and_context_augments_text() -> None:
    heading = {"text": "Short heading", "token_count": 2, "is_heading_like": True}
    rule = {
        "text": "A sufficiently detailed rule applies to this vehicle.",
        "token_count": 10,
        "is_heading_like": False,
        "section_path": ["T TECHNICAL", "T1 General", "T1.1 Definitions"],
    }

    assert not is_retrieval_eligible(heading)
    assert not is_qa_eligible(heading)
    assert is_retrieval_eligible(rule)
    assert embedding_text(rule, "plain") == rule["text"]
    assert "T1.1 Definitions" in embedding_text(rule, "augmented")
    assert "Parent heading: T1.1 Definitions" in embedding_text(rule, "augmented")
    assert rule["text"] in embedding_text(rule, "augmented")

    retriever = HybridRetriever("synthetic", [heading, rule])
    assert retriever.chunks == [rule]


def test_smoke_metrics_report_recall_and_mrr() -> None:
    expected = ["A1.1.1", "A1.1.2"]
    retrieved = [
        [{"rule_id": "A1.1.1"}, {"rule_id": "A1.1.2"}],
        [{"rule_id": "A1.1.1"}, {"rule_id": "A1.1.2"}],
    ]

    result = smoke_metrics(expected, retrieved)

    assert result == {"recall@1": 0.5, "recall@5": 1.0, "recall@10": 1.0, "mrr": 0.75}


def test_table_of_contents_does_not_start_rule_parsing() -> None:
    pages = [
        "Contents\nA ADMINISTRATIVE REGULATIONS 10",
        "A ADMINISTRATIVE REGULATIONS\nA1 COMPETITION OVERVIEW\nA1.1.1 Body text.",
    ]

    chunks, _ = parse_rules_from_pages(pages, "2026_v1.1")

    assert len(chunks) == 1
    assert chunks[0]["page"] == 2
    assert chunks[0]["text"] == "Body text."


def test_continuity_gap_check_flags_deliberately_missing_rule() -> None:
    chunks = [
        {"rule_id": "T3.1.1"},
        {"rule_id": "T3.1.2"},
        {"rule_id": "T3.1.4"},
    ]

    assert continuity_gaps(chunks) == [("T3.1", [3])]


def test_unmatched_id_line_check_flags_malformed_id_shaped_line() -> None:
    assert is_unmatched_id_line("T3.1.4). continuation of another sentence")
    assert not is_unmatched_id_line("T3.1.4 A valid rule start")
    assert not is_unmatched_id_line("A regular unnumbered sentence")


def test_rule_family_partitions_are_stable_and_group_siblings() -> None:
    assert rule_family("T3.2.4") == "T3.2"
    assert rule_partition("T3.2.1") == rule_partition("T3.2.4")
    assert family_partition("T3.2") == family_partition("T3.2")
    assert rule_partition("A1.1.1") == rule_partition("A1.1.1")


def test_calibration_pool_is_split_half_by_rule_and_version_invariant() -> None:
    family = next(
        f"T{number}.2"
        for number in range(1, 100)
        if family_partition(f"T{number}.2") == "calib_iid_pool"
    )
    shared_rules = {f"{family}.{number}" for number in range(1, 11)}
    assignments = build_rule_assignments(shared_rules)
    other_version_rules = build_rule_assignments(shared_rules | {f"{family}.11"})

    assert sum(value == "calibration" for value in assignments.values()) == 5
    assert sum(value == "test_iid" for value in assignments.values()) == 5
    assert all(assignments[rule_id] == other_version_rules[rule_id] for rule_id in shared_rules)


def test_temporal_rules_require_exact_changelog_rule_match() -> None:
    temporal, reliability = changed_rule_ids(
        [
            {"rule": "T3.2.1", "change": "Changed wording"},
            {"rule": "T3.2.1", "change": "Another change"},
            {"rule": "D", "change": "Section moved"},
            {"rule": "T3.2.9", "change": "Removed"},
        ],
        {"T3.2.1"},
    )

    assert temporal == {"T3.2.1"}
    assert reliability["unique_changelog_rule_ids"] == 2
    assert reliability["matched_current_rule_ids"] == 1
    assert reliability["match_rate"] == 0.5
