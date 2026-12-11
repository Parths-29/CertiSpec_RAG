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

## Family counts and concentration

A family is the prefix and first two numeric levels of a rule ID. The largest-family flag is YES when one family exceeds 25% of that partition's rules.

| Partition | Families | Largest family share | >25% flag |
|---|---:|---:|---|
| train | 155 | 17/678 (2.5%) | no |
| calibration | 55 | 7/121 (5.8%) | no |
| test_iid | 56 | 6/124 (4.8%) | no |
| shift_section | 47 | 12/185 (6.5%) | no |
| shift_temporal | 77 | 6/120 (5.0%) | no |

### Five largest families per partition

| Partition | Family | Rule count | Partition share |
|---|---|---:|---:|
| train | T1.1 | 17 | 2.5% |
| train | EV4.10 | 15 | 2.2% |
| train | EV4.5 | 15 | 2.2% |
| train | S3.5 | 14 | 2.1% |
| train | EV5.8 | 12 | 1.8% |
| calibration | IN1.2 | 7 | 5.8% |
| calibration | A1.2 | 6 | 5.0% |
| calibration | D7.6 | 5 | 4.1% |
| calibration | T11.4 | 5 | 4.1% |
| calibration | D2.1 | 4 | 3.3% |
| test_iid | D2.1 | 6 | 4.8% |
| test_iid | IN1.2 | 6 | 4.8% |
| test_iid | T4.8 | 6 | 4.8% |
| test_iid | T3.16 | 5 | 4.0% |
| test_iid | D5.3 | 4 | 3.2% |
| shift_section | EV5.5 | 12 | 6.5% |
| shift_section | T2.8 | 11 | 5.9% |
| shift_section | IN10.1 | 9 | 4.9% |
| shift_section | S4.2 | 8 | 4.3% |
| shift_section | T11.6 | 8 | 4.3% |
| shift_temporal | EV5.5 | 6 | 5.0% |
| shift_temporal | S2.1 | 4 | 3.3% |
| shift_temporal | T9.3 | 4 | 3.3% |
| shift_temporal | S3.5 | 3 | 2.5% |
| shift_temporal | T3.5 | 3 | 2.5% |

## Temporal rule tags

Rule text is compared after Unicode NFKC normalization and whitespace collapsing across all chunks for that ID. `new` means the ID is absent from 2025; `changed` means it exists in 2025 with different normalized text. `unchanged_text` is an audit exception when a changelog-matched ID has identical extracted text.

| Rule ID | Tag | 2025 ID present |
|---|---|---|
| A1.2.4 | changed | yes |
| A6.4.4 | changed | yes |
| A6.4.5 | new | no |
| A6.6.1 | changed | yes |
| CV1.1.1 | changed | yes |
| CV1.3.3 | changed | yes |
| D1.1.10 | new | no |
| D10.1.6 | new | no |
| D10.4.1 | new | no |
| D4.2.2 | changed | yes |
| D4.2.5 | new | no |
| D5.2.4 | changed | yes |
| D6.2.4 | changed | yes |
| D7.2.5 | changed | yes |
| D7.9.2 | changed | yes |
| D8.3.3 | changed | yes |
| D8.3.5 | new | no |
| D9.1.1 | changed | yes |
| D9.4.1 | changed | yes |
| EV1.2.2 | changed | yes |
| EV2.2.2 | changed | yes |
| EV2.2.3 | changed | yes |
| EV3.1.1 | changed | yes |
| EV4.6.5 | changed | yes |
| EV5.3.3 | changed | yes |
| EV5.3.4 | changed | yes |
| EV5.4.7 | changed | yes |
| EV5.4.8 | changed | yes |
| EV5.5.1 | changed | yes |
| EV5.5.11 | changed | yes |
| EV5.5.15 | changed | yes |
| EV5.5.2 | changed | yes |
| EV5.5.7 | changed | yes |
| EV5.5.9 | changed | yes |
| EV5.8.13 | new | no |
| EV5.8.14 | new | no |
| EV7.1.6 | changed | yes |
| EV7.1.9 | changed | yes |
| EV7.2.2 | changed | yes |
| IN1.2.8 | changed | yes |
| IN1.4.1 | changed | yes |
| IN1.5.1 | changed | yes |
| IN11.1.7 | new | no |
| IN11.2.3 | changed | yes |
| IN12.1.8 | changed | yes |
| IN12.1.9 | changed | yes |
| IN2.1.1 | changed | yes |
| IN9.2.1 | changed | yes |
| IN9.2.7 | changed | yes |
| S2.1.1 | changed | yes |
| S2.1.2 | changed | yes |
| S2.1.3 | changed | yes |
| S2.1.4 | new | no |
| S2.2.1 | changed | yes |
| S2.2.5 | changed | yes |
| S2.4.1 | changed | yes |
| S2.4.2 | changed | yes |
| S3.3.2 | changed | yes |
| S3.4.5 | changed | yes |
| S3.5.2 | changed | yes |
| S3.5.8 | changed | yes |
| S3.5.9 | changed | yes |
| T1.2.1 | changed | yes |
| T10.1.1 | changed | yes |
| T10.1.2 | changed | yes |
| T10.2.3 | changed | yes |
| T10.2.7 | new | no |
| T11.1.4 | changed | yes |
| T11.1.8 | new | no |
| T11.12.3 | changed | yes |
| T11.5.2 | changed | yes |
| T11.5.4 | changed | yes |
| T11.6.4 | changed | yes |
| T11.9.1 | changed | yes |
| T12.3.2 | changed | yes |
| T12.3.3 | changed | yes |
| T13.3.13 | changed | yes |
| T13.3.2 | changed | yes |
| T14.1.2 | changed | yes |
| T14.10.5 | changed | yes |
| T14.5.4 | changed | yes |
| T14.5.6 | changed | yes |
| T14.6.1 | changed | yes |
| T14.7.2 | changed | yes |
| T14.7.3 | new | no |
| T14.8.4 | changed | yes |
| T14.8.5 | changed | yes |
| T14.9.1 | changed | yes |
| T14.9.3 | changed | yes |
| T15.1.7 | changed | yes |
| T15.2.2 | changed | yes |
| T15.3.1 | changed | yes |
| T15.3.3 | changed | yes |
| T2.3.2 | changed | yes |
| T3.12.5 | new | no |
| T3.15.3 | changed | yes |
| T3.16.3 | changed | yes |
| T3.16.6 | changed | yes |
| T3.17.7 | new | no |
| T3.19.2 | new | no |
| T3.19.4 | new | no |
| T3.20.2 | new | no |
| T3.4.4 | changed | yes |
| T3.5.2 | changed | yes |
| T3.5.3 | changed | yes |
| T3.5.7 | changed | yes |
| T3.6.3 | changed | yes |
| T3.6.4 | changed | yes |
| T5.7.2 | changed | yes |
| T6.1.10 | changed | yes |
| T6.1.12 | new | no |
| T6.1.4 | changed | yes |
| T7.2.7 | changed | yes |
| T7.3.2 | changed | yes |
| T8.2.1 | changed | yes |
| T9.1.2 | changed | yes |
| T9.3.1 | changed | yes |
| T9.3.2 | new | no |
| T9.3.3 | new | no |
| T9.3.4 | new | no |
| T9.4.1 | new | no |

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

### Unmatched changelog IDs and likely explanations

These are guesses based on the changelog description and exact-ID comparison; no fuzzy remapping is used.

| Rule ID | Changelog description | Likely explanation |
|---|---|---|
| D2 | Renamed “Practice Track” to “Test Area” and moved to A6.6 | Renamed and moved to A6.6; the former D2 identifier likely disappeared. |
| D9 | Standardised scoring and moved to its own section | Scoring was moved to its own section; its destination may use another ID or be a heading rather than a rule chunk. |
| EV5.8 | Clarified requirements for cell temperature sensor placement; Updated requirements for cell temperature sensor placement | Successive updates may have merged or renumbered the rule, or the parser may capture only deeper subrule IDs. |
| IN1.2 | Clarified when the vehicle might drive under own power or autonomously | The clarification may have been folded into a neighboring introductory rule without a standalone IN1.2 ID. |
| S2.2 | Removed redundant rule | The changelog explicitly says this redundant rule was removed. |
| S2.3 | Replaced Pitch Video with Executive & Financial Summary | The pitch video requirement was replaced; the replacement may have another rule ID. |
| S3.2 | Removed redundant rule | The changelog explicitly says this redundant rule was removed. |
| S4.2 | Replaced EDR and DSS with new TVSD | EDR and DSS were replaced by TVSD; the replacement may use another ID. |
| T14.7 | Removed redundant rule | The changelog explicitly says this redundant rule was removed. |
| T15.1 | Allow push-in fittings for ASB | The fitting allowance may have been merged into another rule or emitted only as a deeper subrule. |
| T9 | Moved critical components mounting to T3.3; Unified requirements concerning compressed gas systems and high pressure hydraulic systems | The rule was unified and mounting moved to T3.3; T9 may have been removed or split among destination rules. |
