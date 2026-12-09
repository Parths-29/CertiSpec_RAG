import { useEffect, useState, type FormEvent } from "react";
import { ApiError, askQuestion, getApiBaseUrl, isMockMode } from "../api/client";
import { AnswerWithCitations } from "../components/AnswerWithCitations";
import { ConfidenceMeter } from "../components/ConfidenceMeter";
import { MOCK_SCENARIOS } from "../mocks/askMocks";
import type { AskResponse } from "../types/api";

export function AskPage() {
  const [question, setQuestion] = useState(MOCK_SCENARIOS[0].question);
  const [alpha, setAlpha] = useState(0.1);
  const [selectedRuleId, setSelectedRuleId] = useState<string | null>(null);
  const [result, setResult] = useState<AskResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notImplementedDetail, setNotImplementedDetail] = useState<string | null>(
    null,
  );

  const mock = isMockMode();

  async function executeQuery(nextQuestion: string, nextAlpha: number) {
    if (!nextQuestion.trim()) {
      setError("Please enter an engineering rulebook question before submitting.");
      setNotImplementedDetail(null);
      return;
    }

    setLoading(true);
    setError(null);
    setNotImplementedDetail(null);
    setSelectedRuleId(null);

    try {
      const data = await askQuestion({
        question: nextQuestion,
        coverage_alpha: nextAlpha,
      });
      setResult(data);
    } catch (err) {
      setResult(null);
      if (err instanceof ApiError && err.status === 501) {
        setNotImplementedDetail(err.detail);
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Request failed while contacting the API.",
        );
      }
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
            <span className="eyebrow">Contract v0.2 Demo</span>
            <h1 id="ask-heading" className="page-title" style={{ marginBottom: 0 }}>
              Ask CertiSpec-RAG
            </h1>
          </div>
          <span className="tag">
            {mock ? "PLACEHOLDER MOCK ACTIVE" : `LIVE API (${getApiBaseUrl()})`}
          </span>
        </div>

        {mock && (
          <p className="mono" style={{ fontSize: "0.78rem" }}>
            PLACEHOLDER DATA: Mock rule IDs and excerpts are synthetic demo placeholders, not real Formula Student rulebook text.
          </p>
        )}

        {/* Presets */}
        <div className="stack-sm">
          <span className="field-label" style={{ marginBottom: 0 }}>
            Preset Queries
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
                <span className="no-upper">α</span> = {alpha.toFixed(2)} · Target Coverage ≥{" "}
                {Math.round((1 - alpha) * 100)}%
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
                Adjust <span className="no-upper">α</span> and click Run Query to send POST /ask.
              </span>
            )}
          </div>
        </form>
      </section>

      {/* Loading State */}
      {loading && (
        <section className="box stack-sm" role="status" aria-live="polite">
          <span className="tag">LOADING</span>
          <h2 style={{ fontSize: "1.25rem" }}>Querying verification pipeline...</h2>
          <p className="mono" style={{ fontSize: "0.85rem" }}>
            Sending POST /ask with coverage_alpha={alpha.toFixed(2)}.
          </p>
        </section>
      )}

      {/* 501 Not Implemented State */}
      {!loading && notImplementedDetail !== null && (
        <section
          className="box-inverted stack-md"
          role="status"
          aria-labelledby="not-impl-heading"
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: "0.5rem",
            }}
          >
            <span className="tag tag-inv">HTTP 501 · NOT IMPLEMENTED</span>
            <span className="mono" style={{ fontSize: "0.8rem" }}>
              POST {getApiBaseUrl()}/ask
            </span>
          </div>
          <h2 id="not-impl-heading" style={{ fontSize: "1.65rem" }}>
            Backend returned 501 Not Implemented.
          </h2>
          <p>
            The FastAPI server responded with{" "}
            <code>{`{"detail": "${notImplementedDetail}"}`}</code>. Per{" "}
            <code>docs/api_contract.md</code> (v0.2), <code>/ask</code> is currently an
            intentional stub until the retrieval and conformal pipeline is wired in.
          </p>
          <p className="mono" style={{ fontSize: "0.82rem" }}>
            To preview the full UI with v0.2 placeholder fixtures, set{" "}
            <code>VITE_USE_MOCK=true</code> (or omit it) in <code>web/.env.local</code>.
          </p>
        </section>
      )}

      {/* General Error State */}
      {!loading && error && (
        <div className="notice-banner" role="alert">
          ERROR: {error}
        </div>
      )}

      {/* Result View (v0.2 AskResponse) */}
      {!loading && result && (
        <section className="ask-layout" aria-label="Verification results">
          {/* Left Column: Answer / Abstained, Calibration, Confidence, Claims */}
          <div className="stack-md">
            {result.abstained ? (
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
                    coverage_alpha = {result.coverage_alpha.toFixed(2)}
                  </span>
                </div>
                <h2 style={{ fontSize: "1.75rem" }}>
                  Refused to generate an unverified answer.
                </h2>
                <p>
                  {result.abstain_reason ??
                    "Insufficient conformal evidence or claim verification failed."}
                </p>
                <div
                  className="mono"
                  style={{
                    borderTop: "2px solid var(--cream)",
                    paddingTop: "0.75rem",
                    fontSize: "0.75rem",
                    wordBreak: "break-word",
                  }}
                >
                  CALIBRATION: q_hat={result.calibration.q_hat.toFixed(2)} ·{" "}
                  <span className="no-upper">α</span>={result.calibration.alpha.toFixed(2)} ·
                  n_calibration={result.calibration.n_calibration} · corpus_version=
                  {result.calibration.corpus_version}
                </div>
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
                    ANSWERED · <span className="no-upper">α</span>=
                    {result.coverage_alpha.toFixed(2)}
                  </span>
                </div>

                <AnswerWithCitations
                  answer={result.answer}
                  citedRuleIds={result.cited_rule_ids}
                  selectedRuleId={selectedRuleId}
                  onSelectRule={handleToggleRule}
                />

                <div
                  className="mono"
                  style={{
                    borderTop: "2px solid var(--navy)",
                    paddingTop: "0.75rem",
                    fontSize: "0.75rem",
                    wordBreak: "break-word",
                  }}
                >
                  CALIBRATION: q_hat={result.calibration.q_hat.toFixed(2)} ·{" "}
                  <span className="no-upper">α</span>={result.calibration.alpha.toFixed(2)} ·
                  n_calibration={result.calibration.n_calibration} · corpus_version=
                  {result.calibration.corpus_version}
                </div>
              </article>
            )}

            {/* Confidence Meter */}
            <article className="box">
              <ConfidenceMeter
                confidence={result.confidence}
                abstained={result.abstained}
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
                  {result.claims.filter((c) => c.status !== "supported").length} DROPPED
                </span>
              </div>

              {result.claims.length === 0 ? (
                <p className="mono">No candidate claims emitted.</p>
              ) : (
                <div className="stack-sm">
                  {result.claims.map((claim) => {
                    const isSupported = claim.status === "supported";
                    return (
                      <div
                        key={claim.claim_id}
                        className={`claim-item ${isSupported ? "" : "inverted"}`}
                      >
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            flexWrap: "wrap",
                            gap: "0.5rem",
                          }}
                        >
                          <span className={`tag ${isSupported ? "" : "tag-inv"}`}>
                            {claim.status.toUpperCase()}
                          </span>
                          <span className="mono" style={{ fontSize: "0.75rem" }}>
                            {claim.claim_id}
                            {claim.support_score != null
                              ? ` · support ${claim.support_score.toFixed(2)}`
                              : " · support n/a"}
                            {claim.source_chunk_ids.length > 0
                              ? ` · ${claim.source_chunk_ids.join(", ")}`
                              : ""}
                          </span>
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

            {/* Retained Chunks */}
            <div className="stack-sm">
              <div
                className="mono"
                style={{ fontSize: "0.8rem", fontWeight: 700, textTransform: "uppercase" }}
              >
                Retained Chunks ({result.retained_chunks.length})
              </div>
              {result.retained_chunks.length === 0 ? (
                <div className="chunk-item">
                  <p className="mono" style={{ fontSize: "0.82rem" }}>
                    0 chunks retained at <span className="no-upper">α</span>=
                    {result.coverage_alpha.toFixed(2)}.
                  </p>
                </div>
              ) : (
                result.retained_chunks.map((chunk) => {
                  const isHighlighted = selectedRuleId === chunk.rule_id;
                  return (
                    <div
                      key={chunk.chunk_id}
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
                          {chunk.rule_id}
                        </span>
                        <span className="mono" style={{ fontSize: "0.75rem" }}>
                          {chunk.chunk_id} · score {chunk.score.toFixed(2)}
                        </span>
                      </div>
                      <div className="mono" style={{ fontSize: "0.75rem", fontWeight: 700 }}>
                        {chunk.section}
                      </div>
                      <p style={{ fontSize: "0.88rem" }}>{chunk.text}</p>
                    </div>
                  );
                })
              )}
            </div>

            {/* Dropped Chunks */}
            <div className="stack-sm">
              <div
                className="mono"
                style={{ fontSize: "0.8rem", fontWeight: 700, textTransform: "uppercase" }}
              >
                Dropped Chunks ({result.dropped_chunks.length})
              </div>
              {result.dropped_chunks.length === 0 ? (
                <div className="chunk-item dropped">
                  <p className="mono" style={{ fontSize: "0.82rem" }}>
                    No candidate chunks dropped.
                  </p>
                </div>
              ) : (
                result.dropped_chunks.map((chunk) => (
                  <div key={chunk.chunk_id} className="chunk-item dropped stack-sm">
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "0.5rem",
                        flexWrap: "wrap",
                      }}
                    >
                      <span className="tag">DROPPED · {chunk.rule_id}</span>
                      <span className="mono" style={{ fontSize: "0.75rem" }}>
                        {chunk.chunk_id} · score {chunk.score.toFixed(2)}
                      </span>
                    </div>
                    <p className="mono" style={{ fontSize: "0.8rem" }}>
                      Reason: {chunk.reason}
                    </p>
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
