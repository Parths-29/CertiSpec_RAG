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
from retrieval.hybrid import (
    BM25Index,
    HybridRetriever,
    embedding_text,
    is_qa_eligible,
    is_retrieval_eligible,
    reciprocal_rank_fusion,
)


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
