import type { CoverageAlphaPoint } from "../mocks/resultsMocks";

interface CoverageChartProps {
  data: CoverageAlphaPoint[];
}

export function CoverageChart({ data }: CoverageChartProps) {
  const width = 680;
  const height = 340;
  const pad = { top: 28, right: 28, bottom: 54, left: 64 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const minAlpha = 0.05;
  const maxAlpha = 0.3;
  const minCov = 0.65;
  const maxCov = 1.0;

  const xPos = (alpha: number) =>
    pad.left + ((alpha - minAlpha) / (maxAlpha - minAlpha)) * plotW;

  const yPos = (cov: number) =>
    pad.top + ((maxCov - cov) / (maxCov - minCov)) * plotH;

  const toPolyline = (points: Array<{ x: number; y: number }>) =>
    points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");

  const targetPoints = data.map((d) => ({
    x: xPos(d.alpha),
    y: yPos(d.targetCoverage),
  }));

  const conformalPoints = data.map((d) => ({
    x: xPos(d.alpha),
    y: yPos(d.conformalCoverage),
  }));

  const topKPoints = data.map((d) => ({
    x: xPos(d.alpha),
    y: yPos(d.fixedTopKCoverage),
  }));

  const yTicks = [0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0];

  return (
    <div className="box stack-sm">
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "0.75rem",
        }}
      >
        <h3 style={{ fontSize: "1.1rem" }}>
          Coverage vs. Miscoverage Alpha (Placeholder SVG)
        </h3>
        <span className="tag">PLACEHOLDER, NOT REAL RESULTS</span>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Coverage versus miscoverage alpha chart comparing target 1 minus alpha, conformal filter, and fixed top-k retrieval on placeholder mock data."
        style={{
          width: "100%",
          height: "auto",
          display: "block",
          border: "3px solid #0B1F3A",
          background: "#F3ECDD",
        }}
      >
        {/* Horizontal gridlines and Y axis labels */}
        {yTicks.map((tick) => {
          const y = yPos(tick);
          return (
            <g key={tick}>
              <line
                x1={pad.left}
                y1={y}
                x2={width - pad.right}
                y2={y}
                stroke="#0B1F3A"
                strokeWidth="1"
                strokeDasharray="3 4"
              />
              <text
                x={pad.left - 10}
                y={y + 4}
                textAnchor="end"
                fill="#0B1F3A"
                fontFamily="JetBrains Mono, monospace"
                fontSize="11"
                fontWeight="700"
              >
                {tick.toFixed(2)}
              </text>
            </g>
          );
        })}

        {/* Vertical gridlines and X axis labels */}
        {data.map((d) => {
          const x = xPos(d.alpha);
          return (
            <g key={d.alpha}>
              <line
                x1={x}
                y1={pad.top}
                x2={x}
                y2={height - pad.bottom}
                stroke="#0B1F3A"
                strokeWidth="1"
                strokeDasharray="3 4"
              />
              <text
                x={x}
                y={height - pad.bottom + 20}
                textAnchor="middle"
                fill="#0B1F3A"
                fontFamily="JetBrains Mono, monospace"
                fontSize="11"
                fontWeight="700"
              >
                {d.alpha.toFixed(2)}
              </text>
            </g>
          );
        })}

        {/* Axes */}
        <line
          x1={pad.left}
          y1={pad.top}
          x2={pad.left}
          y2={height - pad.bottom}
          stroke="#0B1F3A"
          strokeWidth="3"
        />
        <line
          x1={pad.left}
          y1={height - pad.bottom}
          x2={width - pad.right}
          y2={height - pad.bottom}
          stroke="#0B1F3A"
          strokeWidth="3"
        />

        {/* Target 1 - alpha diagonal */}
        <polyline
          fill="none"
          stroke="#0B1F3A"
          strokeWidth="2.5"
          strokeDasharray="6 4"
          points={toPolyline(targetPoints)}
        />

        {/* Fixed Top-k baseline */}
        <polyline
          fill="none"
          stroke="#0B1F3A"
          strokeWidth="2"
          strokeDasharray="2 4"
          points={toPolyline(topKPoints)}
        />

        {/* Conformal empirical coverage */}
        <polyline
          fill="none"
          stroke="#0B1F3A"
          strokeWidth="4"
          points={toPolyline(conformalPoints)}
        />

        {/* Square data points for conformal */}
        {conformalPoints.map((pt, idx) => (
          <rect
            key={idx}
            x={pt.x - 5}
            y={pt.y - 5}
            width="10"
            height="10"
            fill="#0B1F3A"
            stroke="#F3ECDD"
            strokeWidth="2"
          />
        ))}

        {/* Hollow square markers for target 1 - alpha */}
        {targetPoints.map((pt, idx) => (
          <rect
            key={`t-${idx}`}
            x={pt.x - 4}
            y={pt.y - 4}
            width="8"
            height="8"
            fill="#F3ECDD"
            stroke="#0B1F3A"
            strokeWidth="2"
          />
        ))}

        {/* Axis Titles */}
        <text
          x={pad.left + plotW / 2}
          y={height - 12}
          textAnchor="middle"
          fill="#0B1F3A"
          fontFamily="JetBrains Mono, monospace"
          fontSize="12"
          fontWeight="700"
        >
          MISCOVERAGE LEVEL ALPHA (α)
        </text>
        <text
          x={18}
          y={pad.top + plotH / 2}
          textAnchor="middle"
          transform={`rotate(-90 18 ${pad.top + plotH / 2})`}
          fill="#0B1F3A"
          fontFamily="JetBrains Mono, monospace"
          fontSize="12"
          fontWeight="700"
        >
          COVERAGE
        </text>
      </svg>

      {/* Legend */}
      <div
        className="mono"
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: "1rem",
          fontSize: "0.78rem",
          fontWeight: 700,
        }}
      >
        <span>■ SOLID LINE: CONFORMAL FILTER (MOCK)</span>
        <span>□ DASHED LINE: TARGET (1 - α)</span>
        <span>··· DOTTED LINE: FIXED TOP-K (K=5)</span>
      </div>
    </div>
  );
}
