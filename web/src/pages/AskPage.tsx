import { useEffect, useState, type FormEvent } from "react";
import { askQuestion, isMockMode } from "../api/client";
import { AnswerWithCitations } from "../components/AnswerWithCitations";
import { ConfidenceMeter } from "../components/ConfidenceMeter";
import { MOCK_SCENARIOS } from "../mocks/askMocks";
import type { AskDemoEnvelope } from "../types/api";

export function AskPage() {
  const [question, setQuestion] = useState(MOCK_SCENARIOS[0].question);
  const [alpha, setAlpha] = useState(0.1);
  const [selectedRuleId, setSelectedRuleId] = useState<string | null>(null);
  const [result, setResult] = useState<AskDemoEnvelope | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mock = isMockMode();

  async function executeQuery(nextQuestion: string, nextAlpha: number) {
    if (!nextQuestion.trim()) {
      setError("Please enter an engineering rulebook question before submitting.");
      return;
    }

    setLoading(true);
    setError(null);
    setSelectedRuleId(null);

    try {
      const data = await askQuestion({
        question: nextQuestion,
        coverage_alpha: nextAlpha,
      });
      setResult(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Request failed while contacting the API.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void executeQuery(MOCK_SCENARIOS[0].question, 0.1);
  }, []);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void executeQuery(question, alpha);
  }

  function handlePreset(presetQuestion: string) {
    setQuestion(presetQuestion);
    void executeQuery(presetQuestion, alpha);
  }

  function handleAlphaChange(nextAlpha: number) {
    setAlpha(nextAlpha);
    if (mock) {
      void executeQuery(question, nextAlpha);
    }
  }

  function handleToggleRule(ruleId: string) {
    setSelectedRuleId((prev) => (prev === ruleId ? null : ruleId));
  }

  const retainedChunks =
    result?.chunks.filter((c) => c.status === "retained") ?? [];
  const droppedChunks =
    result?.chunks.filter((c) => c.status === "dropped") ?? [];

  return (
    <div className="stack-lg">
      <section className="box stack-md" aria-labelledby="ask-heading">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "0.75rem",
          }}
        >
          <div>
            <span className="eyebrow">Interactive Demo</span>
            <h1 id="ask-heading" className="page-title" style={{ marginBottom: 0 }}>
              Ask CertiSpec-RAG
            </h1>
          </div>
          <span className="tag">
            {mock ? "MOCK CONTRACT ACTIVE" : "LIVE BACKEND MODE"}
          </span>
        </div>

        {/* Presets */}
        <div className="stack-sm">
          <span className="field-label" style={{ marginBottom: 0 }}>
            Preset Rulebook Queries
          </span>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.6rem" }}>
            {MOCK_SCENARIOS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => handlePreset(preset.question)}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="stack-md">
          <div>
            <label htmlFor="question-input" className="field-label">
              Engineering Question
            </label>
            <textarea
              id="question-input"
              className="textarea-input"
              rows={3}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a Formula Student rulebook question..."
            />
          </div>

          <div className="box-flat stack-sm">
            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                justifyContent: "space-between",
                alignItems: "center",
                gap: "0.5rem",
              }}
            >
              <label htmlFor="alpha-slider" className="field-label" style={{ marginBottom: 0 }}>
                Miscoverage Alpha (<span className="no-upper">α</span>)
              </label>
              <span className="mono" style={{ fontWeight: 700 }}>
                α = {alpha.toFixed(2)} · Target Coverage ≥ {Math.round((1 - alpha) * 100)}%
              </span>
            </div>

            <input
              id="alpha-slider"
              type="range"
              min={0.05}
              max={0.5}
              step={0.05}
              value={alpha}
              onChange={(e) => handleAlphaChange(Number(e.target.value))}
              className="range-input"
            />

            <div
              className="mono"
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: "0.75rem",
              }}
            >
              <span>0.05 (95% Strict Retain)</span>
              <span>0.25 (Balanced)</span>
              <span>0.50 (Aggressive Prune)</span>
            </div>
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem", alignItems: "center" }}>
            <button type="submit" className="btn" disabled={loading}>
              {loading ? "Evaluating..." : "Run Query"}
            </button>
            {!mock && (
              <span className="mono" style={{ fontSize: "0.8rem" }}>
                Adjust α and click Run Query to send POST /ask.
              </span>
            )}
          </div>
        </form>
      </section>

      {error && (
        <div className="notice-banner" role="alert">
          ERROR: {error}
        </div>
      )}

      {result && (
        <section className="ask-layout" aria-label="Verification results">
          {/* Left Column: Answer / Abstained, Confidence, Claims */}
          <div className="stack-md">
            {result.response.abstained ? (
              <article className="box-inverted stack-md" role="status">
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: "0.5rem",
                  }}
                >
                  <span className="tag tag-inv">STATUS: ABSTAINED</span>
                  <span className="mono" style={{ fontSize: "0.8rem" }}>
                    coverage_alpha = {result.response.coverage_alpha.toFixed(2)}
                  </span>
                </div>
                <h2 style={{ fontSize: "1.75rem" }}>
                  Refused to generate an unverified answer.
                </h2>
                <p>
                  {result.abstainReason ??
                    "Insufficient conformal evidence or claim verification failed."}
                </p>
                <p className="mono" style={{ fontSize: "0.8rem" }}>
                  Zero unsupported statements emitted. Lower α or rephrase toward an explicit rule clause.
                </p>
              </article>
            ) : (
              <article className="box stack-md" aria-labelledby="answer-heading">
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: "0.5rem",
                  }}
                >
                  <h2 id="answer-heading" style={{ fontSize: "1.35rem" }}>
                    Verified Answer
                  </h2>
                  <span className="tag">
                    ANSWERED · <span className="no-upper">α</span>={result.response.coverage_alpha.toFixed(2)}
                  </span>
                </div>

                <AnswerWithCitations
                  answer={result.response.answer}
                  citedRuleIds={result.response.cited_rule_ids}
                  selectedRuleId={selectedRuleId}
                  onSelectRule={handleToggleRule}
                />

                <p className="mono" style={{ fontSize: "0.75rem" }}>
                  Click any rule tag above to highlight its source chunk in the evidence panel.
                </p>
              </article>
            )}

            {/* Confidence Meter */}
            <article className="box">
              <ConfidenceMeter
                confidence={result.response.confidence}
                abstained={result.response.abstained}
              />
            </article>

            {/* Claims List */}
            <article className="box stack-md" aria-labelledby="claims-heading">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "0.5rem",
                }}
              >
                <h2 id="claims-heading" style={{ fontSize: "1.25rem" }}>
                  Claim Verification Log
                </h2>
                <span className="mono" style={{ fontSize: "0.8rem", fontWeight: 700 }}>
                  {result.claims.filter((c) => c.status === "supported").length} SUPPORTED /{" "}
                  {result.claims.filter((c) => c.status === "dropped").length} DROPPED
                </span>
              </div>

              {result.claims.length === 0 ? (
                <p className="mono">No candidate claims generated.</p>
              ) : (
                <div className="stack-sm">
                  {result.claims.map((claim) => {
                    const isSupported = claim.status === "supported";
                    return (
                      <div
                        key={claim.id}
                        className={`claim-item ${isSupported ? "" : "inverted"}`}
                      >
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: "0.5rem",
                          }}
                        >
                          <span className={`tag ${isSupported ? "" : "tag-inv"}`}>
                            {isSupported ? "SUPPORTED" : "DROPPED"}
                          </span>
                          {claim.ruleIds.length > 0 && (
                            <span className="mono" style={{ fontSize: "0.75rem" }}>
                              {claim.ruleIds.join(", ")}
                            </span>
                          )}
                        </div>
                        <p style={{ fontSize: "0.95rem" }}>{claim.text}</p>
                      </div>
                    );
                  })}
                </div>
              )}
            </article>
          </div>

          {/* Right Column: Side Panel with Retained vs Dropped Chunks */}
          <aside className="box stack-md" aria-labelledby="chunks-heading">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "0.5rem",
              }}
            >
              <h2 id="chunks-heading" style={{ fontSize: "1.25rem" }}>
                Evidence Chunks
              </h2>
              {selectedRuleId && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setSelectedRuleId(null)}
                >
                  Clear {selectedRuleId}
                </button>
              )}
            </div>

            {/* Retained */}
            <div className="stack-sm">
              <div
                className="mono"
                style={{ fontSize: "0.8rem", fontWeight: 700, textTransform: "uppercase" }}
              >
                Retained by Conformal Filter ({retainedChunks.length})
              </div>
              {retainedChunks.length === 0 ? (
                <div className="chunk-item">
                  <p className="mono" style={{ fontSize: "0.82rem" }}>
                    0 chunks retained at α={result.response.coverage_alpha.toFixed(2)}.
                  </p>
                </div>
              ) : (
                retainedChunks.map((chunk) => {
                  const isHighlighted = selectedRuleId === chunk.ruleId;
                  return (
                    <div
                      key={chunk.id}
                      className={`chunk-item stack-sm ${isHighlighted ? "highlighted" : ""}`}
                    >
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: "0.5rem",
                          flexWrap: "wrap",
                        }}
                      >
                        <span className={`tag ${isHighlighted ? "tag-inv" : ""}`}>
                          {chunk.ruleId}
                        </span>
                        <span className="mono" style={{ fontSize: "0.75rem" }}>
                          {chunk.id} · score {chunk.score.toFixed(2)}
                        </span>
                      </div>
                      <div className="mono" style={{ fontSize: "0.75rem", fontWeight: 700 }}>
                        {chunk.section}
                      </div>
                      <p style={{ fontSize: "0.88rem" }}>{chunk.excerpt}</p>
                    </div>
                  );
                })
              )}
            </div>

            {/* Dropped */}
            <div className="stack-sm">
              <div
                className="mono"
                style={{ fontSize: "0.8rem", fontWeight: 700, textTransform: "uppercase" }}
              >
                Dropped Chunks ({droppedChunks.length})
              </div>
              {droppedChunks.length === 0 ? (
                <div className="chunk-item dropped">
                  <p className="mono" style={{ fontSize: "0.82rem" }}>
                    No candidate chunks dropped.
                  </p>
                </div>
              ) : (
                droppedChunks.map((chunk) => (
                  <div key={chunk.id} className="chunk-item dropped stack-sm">
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "0.5rem",
                        flexWrap: "wrap",
                      }}
                    >
                      <span className="tag">DROPPED · {chunk.ruleId}</span>
                      <span className="mono" style={{ fontSize: "0.75rem" }}>
                        {chunk.id} · score {chunk.score.toFixed(2)}
                      </span>
                    </div>
                    <div className="mono" style={{ fontSize: "0.75rem", fontWeight: 700 }}>
                      {chunk.section}
                    </div>
                    <p style={{ fontSize: "0.85rem" }}>{chunk.excerpt}</p>
                  </div>
                ))
              )}
            </div>
          </aside>
        </section>
      )}
    </div>
  );
}
