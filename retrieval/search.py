"""Search one ingested corpus with BM25+dense reciprocal-rank fusion."""

from __future__ import annotations

import argparse
import textwrap

from retrieval.hybrid import HybridRetriever


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Corpus version, e.g. 2026_v1.1")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--rebuild-index", action="store_true")
    parser.add_argument("--embedding-text", choices=("plain", "augmented"), default="plain")
    parser.add_argument("query", nargs="+")
    args = parser.parse_args()

    retriever = HybridRetriever.from_version(args.version, embedding_mode=args.embedding_text)
    query = " ".join(args.query)
    results = retriever.search(query, k=args.k, rebuild_index=args.rebuild_index)
    for result in results:
        snippet = textwrap.shorten(str(result["text"]), width=220, placeholder="...")
        print(
            f"{result['rule_id']}  score={result['score']:.6f}  "
            f"[{result['section_path']}]  {snippet}"
        )


if __name__ == "__main__":
    main()
