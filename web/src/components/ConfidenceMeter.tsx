interface ConfidenceMeterProps {
  confidence: number | null;
  abstained: boolean;
}

export function ConfidenceMeter({ confidence, abstained }: ConfidenceMeterProps) {
  const pct =
    confidence === null ? 0 : Math.max(0, Math.min(100, Math.round(confidence * 100)));

  return (
    <div className="stack-sm">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "baseline",
          gap: "0.75rem",
        }}
      >
        <span className="field-label" style={{ marginBottom: 0 }}>
          Confidence Meter
        </span>
        <span className="mono" style={{ fontWeight: 700, fontSize: "1rem" }}>
          {confidence === null ? "NULL (UNSET)" : `${pct}% (${confidence.toFixed(2)})`}
        </span>
      </div>

      <div
        className="meter-track"
        role="progressbar"
        aria-label="Answer confidence"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={confidence === null ? 0 : pct}
      >
        <div
          className="meter-fill"
          style={{
            width: `${pct}%`,
            opacity: abstained ? 0.5 : 1,
          }}
        />
      </div>

      <p className="mono" style={{ fontSize: "0.75rem" }}>
        {confidence === null
          ? "Backend returned confidence: null per api_contract.md draft semantics."
          : abstained
            ? "Below verification threshold — answer suppressed to prevent unsupported claims."
            : "Calibrated confidence across retained evidence and verified claims."}
      </p>
    </div>
  );
}
