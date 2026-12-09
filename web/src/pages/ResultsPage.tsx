import { CoverageChart } from "../components/CoverageChart";
import {
  COVERAGE_VS_ALPHA_MOCK,
  EMBEDDER_COMPARISON_MOCK,
  FILTERING_COMPARISON_MOCK,
  RESULTS_DISCLAIMER,
} from "../mocks/resultsMocks";

export function ResultsPage() {
  return (
    <div className="stack-lg">
      <div className="notice-banner" role="note">
        {RESULTS_DISCLAIMER}
      </div>

      <section className="box stack-sm" aria-labelledby="results-heading">
        <span className="eyebrow">Evaluation Harness Preview</span>
        <h1 id="results-heading" className="page-title">
          Benchmark Results
        </h1>
        <p className="lead">
          Mocked evaluation layout tracking retrieval recall, conformal token efficiency, and empirical coverage across α levels. All numbers below are placeholder data, not real benchmark results.
        </p>
      </section>

      {/* Table 1: Base vs LoRA Embedder */}
      <section className="stack-sm" aria-labelledby="embedder-table-heading">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "0.5rem",
          }}
        >
          <h2 id="embedder-table-heading" className="section-title" style={{ marginBottom: 0 }}>
            Base vs. LoRA Embedder
          </h2>
          <span className="tag">PLACEHOLDER, NOT REAL RESULTS</span>
        </div>

        <div className="mobile-scroll-hint">← Scroll table horizontally →</div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Model</th>
                <th scope="col">Recall@5</th>
                <th scope="col">Recall@10</th>
                <th scope="col">MRR</th>
                <th scope="col">Notes</th>
              </tr>
            </thead>
            <tbody>
              {EMBEDDER_COMPARISON_MOCK.map((row) => (
                <tr key={row.model}>
                  <td>{row.model}</td>
                  <td>{row.recallAt5}</td>
                  <td>{row.recallAt10}</td>
                  <td>{row.mrr}</td>
                  <td>{row.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Table 2: Top-k vs Conformal Filtering */}
      <section className="stack-sm" aria-labelledby="filtering-table-heading">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "0.5rem",
          }}
        >
          <h2 id="filtering-table-heading" className="section-title" style={{ marginBottom: 0 }}>
            Top-k vs. Conformal Filtering
          </h2>
          <span className="tag">PLACEHOLDER, NOT REAL RESULTS</span>
        </div>

        <div className="mobile-scroll-hint">← Scroll table horizontally →</div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Filtering Strategy</th>
                <th scope="col">
                  Target <span className="no-upper">α</span>
                </th>
                <th scope="col">Coverage</th>
                <th scope="col">Avg Context Tokens</th>
                <th scope="col">Abstention Rate</th>
              </tr>
            </thead>
            <tbody>
              {FILTERING_COMPARISON_MOCK.map((row) => (
                <tr key={`${row.strategy}-${row.targetAlpha}`}>
                  <td>{row.strategy}</td>
                  <td>{row.targetAlpha}</td>
                  <td>{row.empiricalCoverage}</td>
                  <td>{row.avgContextTokens}</td>
                  <td>{row.abstentionRate}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Plain SVG Coverage vs Alpha Chart */}
      <section aria-label="Coverage versus alpha SVG chart">
        <CoverageChart data={COVERAGE_VS_ALPHA_MOCK} />
      </section>
    </div>
  );
}
