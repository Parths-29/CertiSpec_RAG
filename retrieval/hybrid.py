"""Hybrid BM25 + dense retrieval with RRF fusion."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

TOKEN_RE = re.compile(r"\w+", re.UNICODE)
MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
INDEX_DIR = ROOT / "data" / "indexes"


def is_retrieval_eligible(chunk: dict[str, Any]) -> bool:
    """Short heading-like chunks stay in source files but are excluded from retrieval."""
    return not bool(chunk.get("is_heading_like", int(chunk.get("token_count", 0)) < 10))


def is_qa_eligible(chunk: dict[str, Any]) -> bool:
    """QA generation should use the same threshold and retain all other rule chunks."""
    return is_retrieval_eligible(chunk)


def embedding_text(chunk: dict[str, Any], mode: str = "plain") -> str:
    text = str(chunk["text"])
    if mode == "plain":
        return text
    if mode != "augmented":
        raise ValueError(f"Unknown embedding text mode: {mode}")
    section_path = chunk.get("section_path", [])
    sections = [str(part) for part in section_path if str(part).strip()]
    parent_heading = sections[-1] if sections else ""
    context = " > ".join(sections)
    return f"{context}\nParent heading: {parent_heading}\nRule: {text}".strip()


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class BM25Index:
    """A small Okapi BM25 implementation over the current corpus chunks."""

    def __init__(
        self,
        documents: Sequence[str],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.documents = [tokenize(document) for document in documents]
        self.k1 = k1
        self.b = b
        self.average_length = (
            sum(map(len, self.documents)) / len(self.documents) if self.documents else 0.0
        )
        self.term_frequencies = [Counter(document) for document in self.documents]
        self.document_frequency: Counter[str] = Counter()
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for index, frequencies in enumerate(self.term_frequencies):
            for term, frequency in frequencies.items():
                self.document_frequency[term] += 1
                self.postings[term].append((index, frequency))

    def scores(self, query: str) -> list[float]:
        scores = [0.0] * len(self.documents)
        count = len(self.documents)
        if count == 0 or self.average_length == 0:
            return scores

        for term in set(tokenize(query)):
            frequency = self.document_frequency.get(term, 0)
            if not frequency:
                continue
            inverse_frequency = math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
            for index, term_frequency in self.postings[term]:
                length = len(self.documents[index])
                denominator = term_frequency + self.k1 * (
                    1 - self.b + self.b * length / self.average_length
                )
                scores[index] += inverse_frequency * term_frequency * (self.k1 + 1) / denominator
        return scores

    def rank(self, query: str, limit: int) -> list[int]:
        scores = self.scores(query)
        return sorted(range(len(scores)), key=lambda index: (-scores[index], index))[:limit]


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[int]], rrf_k: int = 60
) -> list[tuple[int, float]]:
    scores: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, document_index in enumerate(ranking, start=1):
            scores[document_index] += 1.0 / (rrf_k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def read_chunks(version: str, data_dir: Path = PROCESSED_DIR) -> list[dict[str, Any]]:
    path = data_dir / f"chunks_{version}.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}; run python -m ingest.parse_rules first.")
    chunks: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                chunks.append(json.loads(line))
    return chunks


class HybridRetriever:
    """BM25 plus a normalized BGE embedding index persisted in FAISS."""

    def __init__(
        self,
        version: str,
        chunks: Sequence[dict[str, Any]],
        data_path: Path | None = None,
        index_root: Path = INDEX_DIR,
        embedding_mode: str = "plain",
    ) -> None:
        chunks = [chunk for chunk in chunks if is_retrieval_eligible(chunk)]
        if not chunks:
            raise ValueError(f"No chunks available for corpus {version}")
        self.version = version
        self.chunks = list(chunks)
        self.data_path = data_path
        self.index_root = index_root
        if embedding_mode not in {"plain", "augmented"}:
            raise ValueError(f"Unknown embedding text mode: {embedding_mode}")
        self.embedding_mode = embedding_mode
        self.bm25 = BM25Index([str(chunk["text"]) for chunk in self.chunks])
        self._faiss: Any = None
        self._encoder: Any = None

    @classmethod
    def from_version(
        cls,
        version: str,
        data_dir: Path = PROCESSED_DIR,
        index_root: Path = INDEX_DIR,
        embedding_mode: str = "plain",
    ) -> HybridRetriever:
        chunks_path = data_dir / f"chunks_{version}.jsonl"
        return cls(
            version=version,
            chunks=read_chunks(version, data_dir),
            data_path=chunks_path,
            index_root=index_root,
            embedding_mode=embedding_mode,
        )

    def _corpus_hash(self) -> str:
        if self.data_path and self.data_path.exists():
            content = self.data_path.read_bytes()
        else:
            content = json.dumps(self.chunks, sort_keys=True).encode("utf-8")
        return hashlib.sha256(content).hexdigest()

    def _load_dense_index(self, rebuild: bool = False) -> None:
        if self._faiss is not None:
            return
        try:
            import faiss
            from sentence_transformers import SentenceTransformer
        except ImportError as error:
            raise RuntimeError(
                "Dense retrieval requires pip install -e .[retrieval] "
                "(sentence-transformers and faiss-cpu)."
            ) from error

        self._faiss = faiss
        self._encoder = SentenceTransformer(MODEL_NAME)
        directory = self.index_root / self.version / self.embedding_mode
        index_path = directory / "dense.faiss"
        metadata_path = directory / "metadata.json"
        corpus_hash = self._corpus_hash()
        metadata: dict[str, Any] = {}
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        valid = (
            not rebuild
            and index_path.exists()
            and metadata.get("chunks_sha256") == corpus_hash
            and metadata.get("model") == MODEL_NAME
            and metadata.get("embedding_mode") == self.embedding_mode
            and metadata.get("count") == len(self.chunks)
        )
        if valid:
            self._faiss_index = self._faiss.read_index(str(index_path))
            return

        directory.mkdir(parents=True, exist_ok=True)
        embeddings = self._encoder.encode(
            [embedding_text(chunk, self.embedding_mode) for chunk in self.chunks],
            batch_size=32,
            show_progress_bar=True,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        import numpy as np

        embeddings = np.asarray(embeddings, dtype="float32")
        index = self._faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)
        self._faiss.write_index(index, str(index_path))
        metadata_path.write_text(
            json.dumps(
                {
                    "version": self.version,
                    "model": MODEL_NAME,
                    "embedding_mode": self.embedding_mode,
                    "count": len(self.chunks),
                    "chunks_sha256": corpus_hash,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        self._faiss_index = index

    def rank_many(
        self,
        queries: Sequence[str],
        k: int = 5,
        candidate_pool: int = 50,
        rebuild_index: bool = False,
        show_progress: bool = False,
    ) -> dict[str, list[list[dict[str, Any]]]]:
        self._load_dense_index(rebuild=rebuild_index)
        import numpy as np

        pool = min(max(k, candidate_pool), len(self.chunks))
        bm25_score_rows = [self.bm25.scores(query) for query in queries]
        bm25_rankings = [
            sorted(range(len(scores)), key=lambda index: (-scores[index], index))[:pool]
            for scores in bm25_score_rows
        ]
        query_vectors = self._encoder.encode(
            [QUERY_PREFIX + query for query in queries],
            batch_size=32,
            show_progress_bar=show_progress,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        query_vectors = np.asarray(query_vectors, dtype="float32")
        dense_scores, dense_ids = self._faiss_index.search(query_vectors, pool)

        results: list[list[dict[str, Any]]] = []
        dense_results: list[list[dict[str, Any]]] = []
        bm25_results: list[list[dict[str, Any]]] = []
        for row_index, bm25_ranking in enumerate(bm25_rankings):
            dense_ranking = [int(index) for index in dense_ids[row_index] if int(index) >= 0]
            fused = reciprocal_rank_fusion([bm25_ranking, dense_ranking])
            dense_score_map = {
                int(index): float(score)
                for index, score in zip(dense_ids[row_index], dense_scores[row_index], strict=True)
                if int(index) >= 0
            }

            def materialize(ranking: Sequence[int], score_map: dict[int, float]):
                return [
                    {
                        **self.chunks[index],
                        "score": score_map.get(index, 0.0),
                    }
                    for index in ranking[:k]
                ]

            results.append(materialize([index for index, _ in fused], dict(fused)))
            dense_results.append(materialize(dense_ranking, dense_score_map))
            bm25_results.append(
                materialize(
                    bm25_ranking,
                    {index: bm25_score_rows[row_index][index] for index in bm25_ranking},
                )
            )
        return {"dense": dense_results, "bm25": bm25_results, "fused": results}

    def search_many(
        self,
        queries: Sequence[str],
        k: int = 5,
        candidate_pool: int = 50,
        rebuild_index: bool = False,
        show_progress: bool = False,
    ) -> list[list[dict[str, Any]]]:
        return self.rank_many(
            queries,
            k=k,
            candidate_pool=candidate_pool,
            rebuild_index=rebuild_index,
            show_progress=show_progress,
        )["fused"]

    def search(
        self,
        query: str,
        k: int = 5,
        rebuild_index: bool = False,
    ) -> list[dict[str, Any]]:
        return self.search_many(
            [query],
            k=k,
            rebuild_index=rebuild_index,
        )[0]
