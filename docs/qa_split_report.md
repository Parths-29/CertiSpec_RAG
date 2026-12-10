# Synthetic QA split report

Assignment seed: `certispec-qa-split-v1`. Families use the prefix plus first two numeric levels (for example `T3.2` from `T3.2.4`). SHA-256 maps 60% of families to train, 20% to a calibration/IID pool, and 20% to section shift. Rules inside the calibration pool are deterministically split 50/50 into calibration and test_iid; all versions share the same rule assignment.

## Split counts

Counts include eligible (non-heading-like) chunks; rules are unique IDs.

| Partition | Source corpus | Rules | Chunks |
|---|---|---:|---:|
| train | 2025_v1.1 | 678 | 679 |
| calibration | 2025_v1.1 | 121 | 121 |
| test_iid | 2025_v1.1 | 124 | 124 |
| shift_section | 2025_v1.1 | 185 | 186 |
| shift_temporal | 2026_v1.1 | 120 | 124 |

## Top-level prefix counts

Counts are unique rule IDs in each partition.

| Partition | Prefix | Rules |
|---|---|---:|
| train | A | 88 |
| train | CV | 77 |
| train | D | 94 |
| train | EV | 136 |
| train | IN | 19 |
| train | S | 61 |
| train | T | 203 |
| calibration | A | 14 |
| calibration | CV | 3 |
| calibration | D | 21 |
| calibration | EV | 19 |
| calibration | IN | 12 |
| calibration | S | 4 |
| calibration | T | 48 |
| test_iid | A | 13 |
| test_iid | CV | 3 |
| test_iid | D | 25 |
| test_iid | EV | 14 |
| test_iid | IN | 18 |
| test_iid | S | 2 |
| test_iid | T | 49 |
| shift_section | A | 12 |
| shift_section | CV | 13 |
| shift_section | D | 27 |
| shift_section | EV | 16 |
| shift_section | IN | 16 |
| shift_section | S | 19 |
| shift_section | T | 82 |
| shift_temporal | A | 4 |
| shift_temporal | CV | 2 |
| shift_temporal | D | 12 |
| shift_temporal | EV | 20 |
| shift_temporal | IN | 10 |
| shift_temporal | S | 13 |
| shift_temporal | T | 59 |

## Temporal change matching

A unique 2026 v1.1 changelog rule ID is considered temporal when that exact ID is present among current 2026 v1.1 chunks; no fuzzy matching is used.

- Unique changelog IDs: 132
- Exact matches in the current corpus: 121
- Unmatched changelog IDs: 11
- Exact-ID match rate: 91.67%
- Exact-matched changelog IDs: 121; eligible unique rules assigned to shift_temporal: 120.
- Matched IDs absent from 2025 v1.1: 23 (new by exact ID).
- Matched IDs present in 2025 v1.1: 98 (changed by changelog).
- Unmatched examples: D2, D9, EV5.8, IN1.2, S2.2, S2.3, S3.2, S4.2, T14.7, T15.1, T9.
