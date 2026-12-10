# Retrieval smoke test: 2026 v1.1

**Smoke test, not a benchmark.** Each eligible rule's first sentence was used as a query, with that rule ID as the single expected result. There were 1,213 eligible expected rule IDs after excluding chunks flagged `is_heading_like`.

| Embedding text | Method | Recall@1 | Recall@5 | Recall@10 | MRR |
|---|---|---:|---:|---:|---:|
| plain | dense | 0.9926 | 1.0000 | 1.0000 | 0.9960 |
| plain | BM25 | 0.9934 | 0.9992 | 1.0000 | 0.9964 |
| plain | fused | 0.9942 | 1.0000 | 1.0000 | 0.9969 |
| augmented | dense | 0.9555 | 0.9918 | 0.9967 | 0.9725 |
| augmented | BM25 | 0.9934 | 0.9992 | 1.0000 | 0.9964 |
| augmented | fused | 0.9769 | 0.9992 | 1.0000 | 0.9872 |

The augmented embedding text includes the section path, parent heading, and rule text. Both FAISS indexes are stored locally under the gitignored `data/indexes/2026_v1.1/{plain,augmented}/` directories.
