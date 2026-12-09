import type { AskDemoEnvelope, ChunkRecord, ClaimRecord } from "../types/api";

export interface MockScenario {
  id: string;
  label: string;
  question: string;
  keywords: string[];
  /** Threshold above which conformal pruning drops too much evidence and abstains. */
  abstainAboveAlpha: number;
  baseChunks: ChunkRecord[];
  supportedClaims: ClaimRecord[];
  droppedClaims: ClaimRecord[];
  buildAnswer: (alpha: number, abstained: boolean) => string;
  abstainReason: string;
  baseConfidence: number;
}

export const MOCK_SCENARIOS: MockScenario[] = [
  {
    id: "main-hoop-tubing",
    label: "Main hoop tubing spec",
    question: "What are the minimum steel tube dimensions for the Main Hoop?",
    keywords: ["main hoop", "hoop", "tube", "steel", "roll", "wall", "t.3"],
    abstainAboveAlpha: 0.35,
    baseConfidence: 0.94,
    abstainReason:
      "At this high miscoverage alpha, the conformal filter pruned critical structural table chunks below the verification quorum. Refusing to emit unverified dimensional specs.",
    baseChunks: [
      {
        id: "chunk-001",
        ruleId: "T.3.2.1",
        section: "Chassis — Rollover Protection",
        score: 0.96,
        status: "retained",
        excerpt:
          "Synthetic demo rule: Main Hoop primary structure must use seamless carbon or alloy steel tubing with minimum outer diameter 25.0 mm and minimum wall thickness 2.5 mm (or equivalent cross-section per baseline material spec).",
      },
      {
        id: "chunk-002",
        ruleId: "T.3.1.4",
        section: "Chassis — Material Baseline",
        score: 0.89,
        status: "retained",
        excerpt:
          "Synthetic demo rule: Baseline steel minimum yield strength 305 MPa and ultimate tensile strength 365 MPa prior to welding or bending.",
      },
      {
        id: "chunk-003",
        ruleId: "T.3.4.2",
        section: "Chassis — Main Hoop Bracing",
        score: 0.81,
        status: "retained",
        excerpt:
          "Synthetic demo rule: Main Hoop braces must be constructed from closed-section steel tubing with minimum outer diameter 25.0 mm and minimum wall thickness 1.75 mm.",
      },
      {
        id: "chunk-014",
        ruleId: "T.3.9.1",
        section: "Chassis — Inspection Holes",
        score: 0.54,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Non-destructive inspection drillings of 4.5 mm diameter are required in non-critical sections to verify tube wall thickness.",
      },
      {
        id: "chunk-021",
        ruleId: "T.4.1.2",
        section: "Chassis — Firewall Clearance",
        score: 0.41,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Firewall must separate the driver compartment from fuel and high-voltage systems.",
      },
    ],
    supportedClaims: [
      {
        id: "claim-1",
        text: "Main Hoop steel tubing requires at least 25.0 mm outer diameter and 2.5 mm wall thickness [T.3.2.1].",
        status: "supported",
        ruleIds: ["T.3.2.1"],
      },
      {
        id: "claim-2",
        text: "Baseline steel material must meet 305 MPa yield and 365 MPa ultimate tensile strength [T.3.1.4].",
        status: "supported",
        ruleIds: ["T.3.1.4"],
      },
      {
        id: "claim-3",
        text: "Main Hoop bracing tubing requires at least 25.0 mm OD and 1.75 mm wall thickness [T.3.4.2].",
        status: "supported",
        ruleIds: ["T.3.4.2"],
      },
    ],
    droppedClaims: [
      {
        id: "claim-d1",
        text: "Aluminum 6061-T6 is permitted as a direct substitute for the Main Hoop.",
        status: "dropped",
        ruleIds: [],
      },
    ],
    buildAnswer: (alpha, abstained) => {
      if (abstained) {
        return "";
      }
      if (alpha > 0.2) {
        return "Under calibrated evidence retention, the Main Hoop requires steel tubing with at least 25.0 mm outer diameter and 2.5 mm wall thickness [T.3.2.1], meeting baseline 305 MPa yield and 365 MPa UTS [T.3.1.4].";
      }
      return "The Main Hoop must be constructed from steel tubing with a minimum 25.0 mm outer diameter and 2.5 mm wall thickness [T.3.2.1]. Baseline steel properties require at least 305 MPa yield strength and 365 MPa ultimate tensile strength [T.3.1.4], while Main Hoop braces require 25.0 mm OD and 1.75 mm wall thickness [T.3.4.2].";
    },
  },
  {
    id: "tsal-behavior",
    label: "EV TSAL shutdown state",
    question: "How must the Tractive System Active Light (TSAL) behave when the accumulator is isolated?",
    keywords: ["tsal", "tractive", "accumulator", "ev", "light", "isolated", "hv"],
    abstainAboveAlpha: 0.3,
    baseConfidence: 0.88,
    abstainReason:
      "Conformal retention set fell below minimum entailment support for TSAL blink-rate clauses at the chosen alpha threshold.",
    baseChunks: [
      {
        id: "chunk-104",
        ruleId: "EV.4.10.1",
        section: "Electric — Tractive System Active Light",
        score: 0.93,
        status: "retained",
        excerpt:
          "Synthetic demo rule: The TSAL must illuminate solid green whenever the Accumulator Isolation Relays (AIRs) are open and voltage outside the accumulator is below 60 VDC.",
      },
      {
        id: "chunk-108",
        ruleId: "EV.4.10.3",
        section: "Electric — HV Active Indication",
        score: 0.85,
        status: "retained",
        excerpt:
          "Synthetic demo rule: When high voltage (>60 VDC or >25 VAC RMS) is present outside the accumulator container, the TSAL must flash red at 2 Hz to 5 Hz.",
      },
      {
        id: "chunk-119",
        ruleId: "EV.6.1.2",
        section: "Electric — Shutdown Circuit",
        score: 0.62,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Opening any shutdown switch must open all AIRs within 500 ms and discharge intermediate circuit capacitors.",
      },
      {
        id: "chunk-125",
        ruleId: "EV.7.2.1",
        section: "Electric — IMD Latching",
        score: 0.44,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Insulation Monitoring Device faults must latch open the shutdown circuit until manually reset.",
      },
    ],
    supportedClaims: [
      {
        id: "claim-ev1",
        text: "TSAL must show solid green when AIRs are open and external tractive voltage is below 60 VDC [EV.4.10.1].",
        status: "supported",
        ruleIds: ["EV.4.10.1"],
      },
      {
        id: "claim-ev2",
        text: "TSAL must flash red at 2–5 Hz whenever voltage outside the accumulator exceeds 60 VDC [EV.4.10.3].",
        status: "supported",
        ruleIds: ["EV.4.10.3"],
      },
    ],
    droppedClaims: [
      {
        id: "claim-evd1",
        text: "TSAL may be powered directly from the driver dashboard 5V USB rail.",
        status: "dropped",
        ruleIds: [],
      },
      {
        id: "claim-evd2",
        text: "Green indicator must blink at 1 Hz during precharge.",
        status: "dropped",
        ruleIds: [],
      },
    ],
    buildAnswer: (_alpha, abstained) => {
      if (abstained) {
        return "";
      }
      return "When the Accumulator Isolation Relays are open and voltage outside the accumulator is below 60 VDC, the TSAL must indicate solid green [EV.4.10.1]. If voltage above 60 VDC (or 25 VAC RMS) remains outside the container, the TSAL must flash red between 2 Hz and 5 Hz [EV.4.10.3].";
    },
  },
  {
    id: "out-of-scope-abstain",
    label: "Out-of-scope (Abstain demo)",
    question: "Which tire compound wins the wet skidpad event fastest?",
    keywords: ["tire", "skidpad", "fastest", "win", "setup", "compound", "abstain"],
    abstainAboveAlpha: 0.0,
    baseConfidence: 0.24,
    abstainReason:
      "ABSTAINED: No rulebook section prescribes tire compound performance or race strategy. All retrieved candidate chunks fell below conformal calibration and entailment thresholds.",
    baseChunks: [
      {
        id: "chunk-401",
        ruleId: "T.2.5.1",
        section: "Chassis — Tires & Wheels",
        score: 0.34,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Teams must use wet tires declared during technical inspection when track is declared damp or wet.",
      },
      {
        id: "chunk-409",
        ruleId: "D.4.1.1",
        section: "Dynamic Events — Skidpad Procedure",
        score: 0.29,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Each team is permitted two runs with two drivers on the figure-eight skidpad course.",
      },
    ],
    supportedClaims: [],
    droppedClaims: [
      {
        id: "claim-ab1",
        text: "Soft compound rain tires reduce skidpad lap times by 8%.",
        status: "dropped",
        ruleIds: [],
      },
    ],
    buildAnswer: () => "",
  },
];

function matchesKeyword(text: string, keyword: string): boolean {
  const escaped = keyword.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`\\b${escaped}\\b`, "i").test(text);
}

/**
 * Generates deterministic mock AskDemoEnvelope matching docs/api_contract.md.
 */
export function resolveMockAsk(question: string, coverageAlpha: number): AskDemoEnvelope {
  const normalized = question.trim().toLowerCase();
  const alpha = Math.min(0.95, Math.max(0.01, Number(coverageAlpha.toFixed(2))));

  const matched =
    MOCK_SCENARIOS.find((scenario) =>
      scenario.keywords.some((kw) => matchesKeyword(normalized, kw)),
    ) ?? null;

  // Custom question fallback that isn't covered by any mock scenario -> abstains cleanly
  if (!matched) {
    const fallbackChunks: ChunkRecord[] = [
      {
        id: "chunk-901",
        ruleId: "A.1.1.1",
        section: "Administrative — General Scope",
        score: 0.31,
        status: "dropped",
        excerpt:
          "Synthetic demo rule: Technical compliance queries require explicit rulebook clause grounding in the loaded Formula Student corpus.",
      },
    ];
    return {
      source: "mock",
      abstainReason:
        "ABSTAINED: Mock corpus has no calibrated rule evidence matching this custom query. Try one of the preset engineering questions or inspect how abstention protects against hallucination.",
      chunks: fallbackChunks,
      claims: [
        {
          id: "claim-ungrounded",
          text: "No rulebook clause passed conformal retention for this query.",
          status: "dropped",
          ruleIds: [],
        },
      ],
      response: {
        answer: "",
        cited_rule_ids: [],
        retained_chunks: [],
        dropped_claims: ["No rulebook clause passed conformal retention for this query."],
        abstained: true,
        confidence: 0.18,
        coverage_alpha: alpha,
      },
    };
  }

  const abstained = alpha > matched.abstainAboveAlpha;

  // Adjust retained vs dropped chunks based on alpha:
  // Lower alpha => stricter coverage guarantee (1 - alpha higher) => more chunks retained.
  // Higher alpha => smaller prediction set => borderline chunks get pruned.
  const scoreCutoff = Math.min(0.95, 0.55 + alpha * 1.1);
  const chunks: ChunkRecord[] = matched.baseChunks.map((chunk) => {
    const retained = !abstained && chunk.score >= scoreCutoff;
    return {
      ...chunk,
      status: retained ? "retained" : "dropped",
    };
  });

  const retainedChunks = chunks.filter((c) => c.status === "retained");
  const retainedRuleIds = new Set(retainedChunks.map((c) => c.ruleId));

  const supportedClaims = abstained
    ? []
    : matched.supportedClaims.filter((cl) =>
        cl.ruleIds.every((id) => retainedRuleIds.has(id)),
      );

  const droppedBecausePruned = abstained
    ? matched.supportedClaims.map((cl) => ({ ...cl, status: "dropped" as const }))
    : matched.supportedClaims
        .filter((cl) => !cl.ruleIds.every((id) => retainedRuleIds.has(id)))
        .map((cl) => ({ ...cl, status: "dropped" as const }));

  const allDroppedClaims = [...matched.droppedClaims, ...droppedBecausePruned];
  const claims: ClaimRecord[] = [...supportedClaims, ...allDroppedClaims];

  const citedRuleIds = Array.from(
    new Set(supportedClaims.flatMap((cl) => cl.ruleIds)),
  );

  const confidence = abstained
    ? Math.max(0.12, Number((matched.baseConfidence - 0.55).toFixed(2)))
    : Number(Math.max(0.65, matched.baseConfidence - alpha * 0.25).toFixed(2));

  return {
    source: "mock",
    abstainReason: abstained ? matched.abstainReason : undefined,
    chunks,
    claims,
    response: {
      answer: matched.buildAnswer(alpha, abstained),
      cited_rule_ids: citedRuleIds,
      retained_chunks: retainedChunks.map((c) => c.id),
      dropped_claims: allDroppedClaims.map((c) => c.text),
      abstained,
      confidence,
      coverage_alpha: alpha,
    },
  };
}
