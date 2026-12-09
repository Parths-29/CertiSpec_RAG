import { Link } from "react-router-dom";

const STEPS = [
  {
    index: "01",
    title: "Retrieve",
    detail:
      "Dense and rule-structure retrieval pulls candidate clauses and tables from the Formula Student rulebook.",
  },
  {
    index: "02",
    title: "Filter with conformal guarantee",
    detail:
      "Split conformal prediction retains only chunks needed to meet your 1 - α miscoverage budget and drops noise.",
  },
  {
    index: "03",
    title: "Verify claims",
    detail:
      "Every generated statement is checked against retained chunks. Unsupported claims are dropped—or the system abstains.",
  },
];

const REFUSALS = [
  {
    code: "OUT OF CORPUS",
    text: "Race strategy, setup opinions, or hardware choices not specified in the rulebook.",
  },
  {
    code: "INSUFFICIENT COVERAGE",
    text: "Queries where conformal calibration leaves too few supporting chunks at the requested α level.",
  },
  {
    code: "FAILED ENTAILMENT",
    text: "Draft claims that contradict or extrapolate beyond the exact cited rule text.",
  },
  {
    code: "AMBIGUOUS CROSS-REF",
    text: "Cross-section or exception lookups when prerequisite definition clauses were pruned.",
  },
];

export function HomePage() {
  return (
    <div className="stack-lg">
      {/* Hero */}
      <section className="box stack-md" aria-labelledby="hero-heading">
        <div>
          <span className="eyebrow">Formula Student Rulebook QA</span>
          <h1 id="hero-heading" className="page-title">
            Answers you can audit.
          </h1>
          <p className="lead">
            CertiSpec-RAG pairs conformal evidence filtering with claim-level verification so every engineering answer cites exact rule IDs—or explicitly abstains.
          </p>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem" }}>
          <Link to="/ask" className="btn">
            Ask the Demo →
          </Link>
          <Link to="/method" className="btn btn-secondary">
            Inspect Method
          </Link>
        </div>
      </section>

      {/* 3-Step Strip */}
      <section aria-labelledby="steps-heading" className="stack-sm">
        <h2 id="steps-heading" className="section-title">
          Three-Stage Guarantee
        </h2>
        <div className="grid-3">
          {STEPS.map((step) => (
            <article key={step.index} className="grid-3-cell stack-sm">
              <span className="tag">{step.index}</span>
              <h3 style={{ fontSize: "1.25rem" }}>{step.title}</h3>
              <p>{step.detail}</p>
            </article>
          ))}
        </div>
      </section>

      {/* What it refuses to answer */}
      <section
        className="box-inverted stack-md"
        aria-labelledby="refusal-heading"
      >
        <div>
          <span className="eyebrow">Hard Abstention Policy</span>
          <h2 id="refusal-heading" className="section-title">
            What it refuses to answer
          </h2>
          <p style={{ maxWidth: "66ch" }}>
            A compliance assistant that guesses on chassis tubes or high-voltage shutdown rules is worse than silence. CertiSpec-RAG halts and reports <code className="tag-inv" style={{ padding: "0.1rem 0.4rem" }}>ABSTAINED</code> whenever verification fails:
          </p>
        </div>

        <div className="grid-2">
          {REFUSALS.map((item) => (
            <div
              key={item.code}
              style={{
                border: "2px solid var(--cream)",
                padding: "1rem",
              }}
              className="stack-sm"
            >
              <span className="tag tag-inv">{item.code}</span>
              <p>{item.text}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
