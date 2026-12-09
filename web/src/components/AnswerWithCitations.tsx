import { Fragment } from "react";

interface AnswerWithCitationsProps {
  answer: string;
  citedRuleIds: string[];
  selectedRuleId: string | null;
  onSelectRule: (ruleId: string) => void;
}

const CITATION_REGEX = /\[([A-Z]+\.\d+(?:\.\d+)*)\]/g;

export function AnswerWithCitations({
  answer,
  citedRuleIds,
  selectedRuleId,
  onSelectRule,
}: AnswerWithCitationsProps) {
  const parts = answer.split(CITATION_REGEX);

  return (
    <div className="stack-md">
      <p style={{ fontSize: "1.1rem", lineHeight: 1.7 }}>
        {parts.map((part, index) => {
          const isRuleId = index % 2 === 1;
          if (isRuleId) {
            return null;
          }

          const prevRuleId = index > 0 ? parts[index - 1] : null;
          const leadingPunctMatch = prevRuleId ? part.match(/^([.,;:!?])(.*)$/s) : null;
          const leadingPunct = leadingPunctMatch ? leadingPunctMatch[1] : "";
          const restText = leadingPunctMatch ? leadingPunctMatch[2] : part;

          return (
            <Fragment key={index}>
              {prevRuleId && (
                <span style={{ whiteSpace: "nowrap" }}>
                  <button
                    type="button"
                    onClick={() => onSelectRule(prevRuleId)}
                    className={`tag tag-btn ${selectedRuleId === prevRuleId ? "selected" : ""}`}
                    style={{ margin: "0 0.25rem", verticalAlign: "baseline" }}
                    aria-pressed={selectedRuleId === prevRuleId}
                    title={`Inspect evidence chunk for rule ${prevRuleId}`}
                  >
                    {prevRuleId}
                  </button>
                  {leadingPunct}
                </span>
              )}
              {restText}
            </Fragment>
          );
        })}
      </p>

      {citedRuleIds.length > 0 && (
        <div
          style={{
            borderTop: "2px solid var(--navy)",
            paddingTop: "0.75rem",
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: "0.5rem",
          }}
        >
          <span className="mono" style={{ fontSize: "0.78rem", fontWeight: 700 }}>
            CITED RULE IDS:
          </span>
          {citedRuleIds.map((ruleId) => {
            const isSelected = selectedRuleId === ruleId;
            return (
              <button
                key={ruleId}
                type="button"
                onClick={() => onSelectRule(ruleId)}
                className={`tag tag-btn ${isSelected ? "selected" : ""}`}
                aria-pressed={isSelected}
              >
                {ruleId}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
