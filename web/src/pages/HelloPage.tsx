import { Link } from "react-router-dom";
import { GITHUB_REPO_URL } from "../components/Footer";

const STACK_ROWS = [
  {
    layer: "Frontend UI",
    tech: "Vite + React + TypeScript + React Router + Plain CSS",
  },
  {
    layer: "API Layer",
    tech: "FastAPI + Pydantic v2 (stubbed per docs/api_contract.md)",
  },
  {
    layer: "Retrieval & Tuning",
    tech: "Chunked FS rulebook index + LoRA-adapted dense embedder",
  },
  {
    layer: "Calibration & Audit",
    tech: "Split conformal chunk filter (α) + post-hoc claim verifier",
  },
];

export function HelloPage() {
  return (
    <div className="stack-lg">
      <section className="box stack-md" aria-labelledby="hello-heading">
        <div>
          <span className="eyebrow">Orientation</span>
          <h1 id="hello-heading" className="page-title">
            Hello, Engineer.
          </h1>
          <p className="lead">
            Welcome to CertiSpec-RAG—a research scaffold exploring how retrieval-augmented generation can become auditable for safety-critical engineering rulebooks.
          </p>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem" }}>
          <Link to="/ask" className="btn">
            Try /ask Demo →
          </Link>
          <Link to="/results" className="btn btn-secondary">
            View Placeholder Results
          </Link>
        </div>
      </section>

      <section className="grid-2" aria-label="Project details">
        <article className="box stack-sm">
          <span className="tag">01 / WHAT IT IS</span>
          <h2 style={{ fontSize: "1.5rem" }}>Calibrated Rulebook RAG</h2>
          <p>
            Formula Student teams spend hundreds of hours checking chassis, aero, and EV accumulator rules. Standard RAG retrieves a fixed top-k list and writes fluent prose even when critical clauses are missing.
          </p>
          <p>
            CertiSpec-RAG replaces guesswork with a conformal retention set controlled by miscoverage level <code>α</code>, inline rule IDs, and explicit abstention when claims lack support.
          </p>
        </article>

        <article className="box-inverted stack-sm">
          <span className="tag tag-inv">02 / WHO BUILT IT</span>
          <h2 style={{ fontSize: "1.5rem" }}>Parth Sharma</h2>
          <p>
            Designed and built by <strong>Parth Sharma</strong> as an end-to-end engineering research project combining domain-adapted retrieval, distribution-free uncertainty quantification, and strict citation auditing.
          </p>
          <p className="mono" style={{ fontSize: "0.85rem" }}>
            Repo status: UI scaffold on branch ui/initial with mock contract data matching docs/api_contract.md.
          </p>
        </article>
      </section>

      <section className="stack-sm" aria-labelledby="stack-heading">
        <h2 id="stack-heading" className="section-title">
          Tech Stack
        </h2>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Layer</th>
                <th scope="col">Technology</th>
              </tr>
            </thead>
            <tbody>
              {STACK_ROWS.map((row) => (
                <tr key={row.layer}>
                  <td>{row.layer}</td>
                  <td>{row.tech}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="box stack-sm" aria-labelledby="links-heading">
        <h2 id="links-heading" className="section-title">
          Repo &amp; Documentation
        </h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem" }}>
          <a
            href={GITHUB_REPO_URL}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary"
          >
            GitHub Repository ↗
          </a>
          <a
            href={`${GITHUB_REPO_URL}/blob/main/README.md`}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary"
          >
            Project README ↗
          </a>
          <a
            href={`${GITHUB_REPO_URL}/blob/main/docs/api_contract.md`}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary"
          >
            docs/api_contract.md ↗
          </a>
          <a
            href={`${GITHUB_REPO_URL}/blob/main/docs/DATA_POLICY.md`}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary"
          >
            docs/DATA_POLICY.md ↗
          </a>
        </div>
      </section>
    </div>
  );
}
