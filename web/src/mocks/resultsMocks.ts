export interface EmbedderMetricRow {
  model: string;
  recallAt5: string;
  recallAt10: string;
  mrr: string;
  notes: string;
}

export interface FilteringMetricRow {
  strategy: string;
  targetAlpha: string;
  empiricalCoverage: string;
  avgContextTokens: number;
  abstentionRate: string;
}

export interface CoverageAlphaPoint {
  alpha: number;
  targetCoverage: number;
  conformalCoverage: number;
  fixedTopKCoverage: number;
}

export const RESULTS_DISCLAIMER =
  "PLACEHOLDER, NOT REAL RESULTS — SYNTHETIC MOCK BENCHMARK DATA FOR UI SCAFFOLDING.";

export const EMBEDDER_COMPARISON_MOCK: EmbedderMetricRow[] = [
  {
    model: "Base Dense Embedder (frozen)",
    recallAt5: "0.712",
    recallAt10: "0.804",
    mrr: "0.648",
    notes: "Misses cross-referenced FS section IDs",
  },
  {
    model: "LoRA Fine-Tuned Embedder (rank 16)",
    recallAt5: "0.864",
    recallAt10: "0.938",
    mrr: "0.811",
    notes: "Trained on synthetic rule-clause pairs",
  },
];

export const FILTERING_COMPARISON_MOCK: FilteringMetricRow[] = [
  {
    strategy: "Fixed Top-k (k = 5)",
    targetAlpha: "n/a",
    empiricalCoverage: "0.790",
    avgContextTokens: 1620,
    abstentionRate: "0.0%",
  },
  {
    strategy: "Fixed Top-k (k = 12)",
    targetAlpha: "n/a",
    empiricalCoverage: "0.915",
    avgContextTokens: 3890,
    abstentionRate: "0.0%",
  },
  {
    strategy: "Split Conformal Filter",
    targetAlpha: "0.10",
    empiricalCoverage: "0.912",
    avgContextTokens: 1180,
    abstentionRate: "8.4%",
  },
  {
    strategy: "Split Conformal Filter",
    targetAlpha: "0.05",
    empiricalCoverage: "0.956",
    avgContextTokens: 1840,
    abstentionRate: "5.1%",
  },
];

export const COVERAGE_VS_ALPHA_MOCK: CoverageAlphaPoint[] = [
  { alpha: 0.05, targetCoverage: 0.95, conformalCoverage: 0.96, fixedTopKCoverage: 0.79 },
  { alpha: 0.1, targetCoverage: 0.9, conformalCoverage: 0.91, fixedTopKCoverage: 0.79 },
  { alpha: 0.15, targetCoverage: 0.85, conformalCoverage: 0.86, fixedTopKCoverage: 0.79 },
  { alpha: 0.2, targetCoverage: 0.8, conformalCoverage: 0.82, fixedTopKCoverage: 0.79 },
  { alpha: 0.25, targetCoverage: 0.75, conformalCoverage: 0.77, fixedTopKCoverage: 0.79 },
  { alpha: 0.3, targetCoverage: 0.7, conformalCoverage: 0.72, fixedTopKCoverage: 0.79 },
];
