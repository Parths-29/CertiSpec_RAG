const PIPELINE_STAGES = [
  {
    step: "01",
    name: "PDF",
    explanation:
      "Ingests the raw Formula Student rulebook PDF locally (never committed to git) and preserves section numbers like T.3.2.1.",
  },
  {
    step: "02",
    name: "Chunks",
    explanation:
      "Splits rules into clause-aligned chunks tagged with rule IDs, headings, and table metadata.",
  },
  {
    step: "03",
    name: "Retrieval",
    explanation:
      "Encodes the question with a LoRA-tuned embedder and scores candidate chunks by similarity plus graph cross-references.",
  },
  {
    step: "04",
    name: "Conformal Filter",
    explanation:
      "Applies a calibrated nonconformity cutoff determined by α. Keeps chunks meeting the threshold; prunes irrelevant ones.",
  },
  {
    step: "05",
    name: "Generate",
    explanation:
      "Synthesizes a concise answer strictly from retained chunks, attaching inline rule ID citations.",
  },
  {
    step: "06",
    name: "Claim Check",
    explanation:
      "Decomposes the draft into atomic claims and verifies entailment against retained chunks, dropping any unsupported claim.",
  },
  {
    step: "07",
    name: "Answer or Abstain",
    explanation:
      "Ships the verified answer with cited rule IDs—or triggers ABSTAINED when evidence or verification falls short.",
  },
];

export function MethodPage() {
  return (
    <div className="stack-lg">
      <section className="box stack-sm" aria-labelledby="method-heading">
        <span className="eyebrow">Architecture</span>
        <h1 id="method-heading" className="page-title">
          Verification Pipeline
        </h1>
        <p className="lead">
          Seven deterministic gates turn raw rulebook PDFs into auditable answers—or a deliberate refusal.
        </p>
      </section>

      <section aria-labelledby="diagram-heading" className="stack-sm">
        <h2 id="diagram-heading" className="section-title">
          Pipeline Flow
        </h2>

        <div className="pipeline-flow" role="list">
          {PIPELINE_STAGES.map((stage) => (
            <article key={stage.step} className="pipeline-stage" role="listitem">
              <div className="pipeline-stage-head">
                <span className="pipeline-stage-step">STAGE {stage.step}</span>
                <span>{stage.name}</span>
              </div>
              <div className="pipeline-stage-body">
                <p>{stage.explanation}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="box-inverted stack-md" aria-labelledby="alpha-heading">
        <div>
          <span className="eyebrow">Calibration Semantics</span>
          <h2 id="alpha-heading" className="section-title">
            What the <span className="no-upper">α</span> Guarantee Means
          </h2>
        </div>

        <p style={{ maxWidth: "70ch" }}>
          In <code>POST /ask</code>, <code>coverage_alpha</code> (α ∈ (0, 1)) sets your tolerated miscoverage rate. Using a held-out calibration set of rulebook questions, split conformal prediction chooses a retrieval score cutoff so that:
        </p>

        <div
          style={{
            border: "2px solid var(--cream)",
            padding: "1rem 1.25rem",
            fontFamily: "var(--font-mono)",
            fontSize: "0.95rem",
            fontWeight: 700,
          }}
        >
          P(ground-truth rule chunk ∈ retained_chunks) ≥ 1 - α
        </div>

        <div className="grid-2">
          <div style={{ border: "2px solid var(--cream)", padding: "1rem" }} className="stack-sm">
            <span className="tag tag-inv">
              <span>
                LOWER <span className="no-upper">α</span> (E.G. 0.05)
              </span>
            </span>
            <p>
              Higher 95% coverage target. The filter retains more borderline chunks so critical clauses are rarely missed, at the cost of a slightly larger context window.
            </p>
          </div>
          <div style={{ border: "2px solid var(--cream)", padding: "1rem" }} className="stack-sm">
            <span className="tag tag-inv">
              <span>
                HIGHER <span className="no-upper">α</span> (E.G. 0.30+)
              </span>
            </span>
            <p>
              Aggressive pruning for compact context. More chunks get dropped; if essential evidence falls below the cutoff, the Claim Check forces an <code>ABSTAINED</code> response rather than hallucinating.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
