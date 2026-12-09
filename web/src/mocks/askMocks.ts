import type {
  AskResponse,
  Calibration,
  Claim,
  DroppedChunk,
  RetainedChunk,
} from "../types/api";

export interface MockScenario {
  id: string;
  label: string;
  question: string;
  keywords: string[];
  /** Threshold above which conformal pruning drops too much evidence and abstains. */
  abstainAboveAlpha: number;
  baseChunks: RetainedChunk[];
  supportedClaims: Array<{
    claim_id: string;
    text: string;
    support_score: number;
    rule_id: string;
    source_chunk_ids: string[];
  }>;
  droppedClaims: Claim[];
  buildAnswer: (alpha: number, abstained: boolean) => string;
  abstainReason: string;
  baseConfidence: number;
}

const PLACEHOLDER_CORPUS_VERSION = "placeholder-fs-2026-mock";
const PLACEHOLDER_N_CALIBRATION = 240;

export const MOCK_SCENARIOS: MockScenario[] = [
  {
    id: "main-hoop-tubing",
    label: "Main hoop tubing spec",
    question: "What are the minimum steel tube dimensions for the Main Hoop?",
    keywords: ["main hoop", "hoop", "tube", "steel", "roll", "wall", "t.3"],
    abstainAboveAlpha: 0.35,
    baseConfidence: 0.94,
    abstainReason:
      "PLACEHOLDER ABSTAIN: At this miscoverage alpha, conformal pruning dropped critical dimensional chunks below verification quorum.",
    baseChunks: [
      {
        chunk_id: "chunk-001",
        rule_id: "T.3.2.1",
        section: "PLACEHOLDER — Chassis / Rollover Protection",
        score: 0.96,
        text: "PLACEHOLDER (not real FS rulebook text): Mock Main Hoop primary structure requires seamless steel tubing with minimum 25.0 mm outer diameter and 2.5 mm wall thickness.",
      },
      {
        chunk_id: "chunk-002",
        rule_id: "T.3.1.4",
        section: "PLACEHOLDER — Chassis / Material Baseline",
        score: 0.89,
        text: "PLACEHOLDER (not real FS rulebook text): Mock baseline steel minimum yield strength 305 MPa and ultimate tensile strength 365 MPa prior to forming.",
      },
      {
        chunk_id: "chunk-003",
        rule_id: "T.3.4.2",
        section: "PLACEHOLDER — Chassis / Main Hoop Bracing",
        score: 0.81,
        text: "PLACEHOLDER (not real FS rulebook text): Mock Main Hoop braces require closed-section steel tubing with minimum 25.0 mm OD and 1.75 mm wall thickness.",
      },
      {
        chunk_id: "chunk-014",
        rule_id: "T.3.9.1",
        section: "PLACEHOLDER — Chassis / Inspection Holes",
        score: 0.54,
        text: "PLACEHOLDER (not real FS rulebook text): Mock inspection drillings of 4.5 mm diameter are required in non-critical sections.",
      },
      {
        chunk_id: "chunk-021",
        rule_id: "T.4.1.2",
        section: "PLACEHOLDER — Chassis / Firewall Clearance",
        score: 0.41,
        text: "PLACEHOLDER (not real FS rulebook text): Mock firewall separates the driver compartment from fuel and high-voltage systems.",
      },
    ],
    supportedClaims: [
      {
        claim_id: "claim-001",
        text: "PLACEHOLDER: Main Hoop steel tubing requires at least 25.0 mm outer diameter and 2.5 mm wall thickness [T.3.2.1].",
        support_score: 0.95,
        rule_id: "T.3.2.1",
        source_chunk_ids: ["chunk-001"],
      },
      {
        claim_id: "claim-002",
        text: "PLACEHOLDER: Baseline steel material must meet 305 MPa yield and 365 MPa ultimate tensile strength [T.3.1.4].",
        support_score: 0.89,
        rule_id: "T.3.1.4",
        source_chunk_ids: ["chunk-002"],
      },
      {
        claim_id: "claim-003",
        text: "PLACEHOLDER: Main Hoop bracing tubing requires at least 25.0 mm OD and 1.75 mm wall thickness [T.3.4.2].",
        support_score: 0.82,
        rule_id: "T.3.4.2",
        source_chunk_ids: ["chunk-003"],
      },
    ],
    droppedClaims: [
      {
        claim_id: "claim-004",
        text: "PLACEHOLDER: Aluminum 6061-T6 is permitted as a direct substitute for the Main Hoop.",
        status: "dropped",
        support_score: 0.14,
        source_chunk_ids: [],
      },
    ],
    buildAnswer: (alpha, abstained) => {
      if (abstained) {
        return "";
      }
      if (alpha > 0.2) {
        return "PLACEHOLDER ANSWER: Under calibrated evidence retention, the Main Hoop requires steel tubing with at least 25.0 mm outer diameter and 2.5 mm wall thickness [T.3.2.1], meeting baseline 305 MPa yield and 365 MPa UTS [T.3.1.4].";
      }
      return "PLACEHOLDER ANSWER: The Main Hoop must be constructed from steel tubing with a minimum 25.0 mm outer diameter and 2.5 mm wall thickness [T.3.2.1]. Baseline steel properties require at least 305 MPa yield strength and 365 MPa ultimate tensile strength [T.3.1.4], while Main Hoop braces require 25.0 mm OD and 1.75 mm wall thickness [T.3.4.2].";
    },
  },
  {
    id: "tsal-behavior",
    label: "EV TSAL shutdown state",
    question:
      "How must the Tractive System Active Light (TSAL) behave when the accumulator is isolated?",
    keywords: ["tsal", "tractive", "accumulator", "ev", "light", "isolated", "hv"],
    abstainAboveAlpha: 0.3,
    baseConfidence: 0.88,
    abstainReason:
      "PLACEHOLDER ABSTAIN: Conformal retention set fell below minimum entailment support for TSAL clauses at the chosen alpha level.",
    baseChunks: [
      {
        chunk_id: "chunk-104",
        rule_id: "EV.4.10.1",
        section: "PLACEHOLDER — Electric / Tractive System Active Light",
        score: 0.93,
        text: "PLACEHOLDER (not real FS rulebook text): Mock TSAL illuminates solid green when AIRs are open and external voltage is below 60 VDC.",
      },
      {
        chunk_id: "chunk-108",
        rule_id: "EV.4.10.3",
        section: "PLACEHOLDER — Electric / HV Active Indication",
        score: 0.85,
        text: "PLACEHOLDER (not real FS rulebook text): Mock TSAL flashes red at 2 Hz to 5 Hz when voltage outside the accumulator exceeds 60 VDC.",
      },
      {
        chunk_id: "chunk-119",
        rule_id: "EV.6.1.2",
        section: "PLACEHOLDER — Electric / Shutdown Circuit",
        score: 0.62,
        text: "PLACEHOLDER (not real FS rulebook text): Mock shutdown switch opening disconnects all AIRs within 500 ms.",
      },
      {
        chunk_id: "chunk-125",
        rule_id: "EV.7.2.1",
        section: "PLACEHOLDER — Electric / IMD Latching",
        score: 0.44,
        text: "PLACEHOLDER (not real FS rulebook text): Mock IMD faults latch open the shutdown circuit until manually reset.",
      },
    ],
    supportedClaims: [
      {
        claim_id: "claim-101",
        text: "PLACEHOLDER: TSAL shows solid green when AIRs are open and external voltage is below 60 VDC [EV.4.10.1].",
        support_score: 0.93,
        rule_id: "EV.4.10.1",
        source_chunk_ids: ["chunk-104"],
      },
      {
        claim_id: "claim-102",
        text: "PLACEHOLDER: TSAL flashes red at 2–5 Hz whenever voltage outside the accumulator exceeds 60 VDC [EV.4.10.3].",
        support_score: 0.86,
        rule_id: "EV.4.10.3",
        source_chunk_ids: ["chunk-108"],
      },
    ],
    droppedClaims: [
      {
        claim_id: "claim-103",
        text: "PLACEHOLDER: TSAL may be powered directly from the driver dashboard 5V USB rail.",
        status: "dropped",
        support_score: 0.11,
        source_chunk_ids: [],
      },
      {
        claim_id: "claim-104",
        text: "PLACEHOLDER: Green indicator must blink at 1 Hz during precharge.",
        status: "dropped",
        support_score: null,
        source_chunk_ids: [],
      },
    ],
    buildAnswer: (_alpha, abstained) => {
      if (abstained) {
        return "";
      }
      return "PLACEHOLDER ANSWER: When the Accumulator Isolation Relays are open and voltage outside the accumulator is below 60 VDC, the TSAL must indicate solid green [EV.4.10.1]. If voltage above 60 VDC remains outside the container, the TSAL must flash red between 2 Hz and 5 Hz [EV.4.10.3].";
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
      "PLACEHOLDER ABSTAIN: No rulebook section prescribes tire compound performance or race strategy. All candidate chunks fell below conformal calibration and entailment thresholds.",
    baseChunks: [
      {
        chunk_id: "chunk-401",
        rule_id: "T.2.5.1",
        section: "PLACEHOLDER — Chassis / Tires & Wheels",
        score: 0.34,
        text: "PLACEHOLDER (not real FS rulebook text): Mock teams declare wet tires during technical inspection.",
      },
      {
        chunk_id: "chunk-409",
        rule_id: "D.4.1.1",
        section: "PLACEHOLDER — Dynamic Events / Skidpad Procedure",
        score: 0.29,
        text: "PLACEHOLDER (not real FS rulebook text): Mock each team receives two runs with two drivers on the skidpad course.",
      },
    ],
    supportedClaims: [],
    droppedClaims: [
      {
        claim_id: "claim-401",
        text: "PLACEHOLDER: Soft compound rain tires reduce skidpad lap times by 8%.",
        status: "dropped",
        support_score: 0.09,
        source_chunk_ids: [],
      },
    ],
    buildAnswer: () => "",
  },
];

function matchesKeyword(text: string, keyword: string): boolean {
  const escaped = keyword.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`\\b${escaped}\\b`, "i").test(text);
}

function buildCalibration(alpha: number): Calibration {
  const qHat = Number(Math.max(0.08, Math.min(0.45, 0.36 - alpha * 0.45)).toFixed(2));
  return {
    q_hat: qHat,
    alpha,
    n_calibration: PLACEHOLDER_N_CALIBRATION,
    corpus_version: PLACEHOLDER_CORPUS_VERSION,
  };
}

/**
 * Generates deterministic mock AskResponse matching docs/api_contract.md v0.2.
 */
export function resolveMockAsk(question: string, coverageAlpha: number): AskResponse {
  const normalized = question.trim().toLowerCase();
  const alpha = Math.min(0.95, Math.max(0.01, Number(coverageAlpha.toFixed(2))));
  const calibration = buildCalibration(alpha);

  const matched =
    MOCK_SCENARIOS.find((scenario) =>
      scenario.keywords.some((kw) => matchesKeyword(normalized, kw)),
    ) ?? null;

  if (!matched) {
    return {
      answer: "",
      cited_rule_ids: [],
      abstained: true,
      abstain_reason:
        "PLACEHOLDER ABSTAIN: Mock corpus has no calibrated rule evidence matching this custom query. Try one of the preset engineering questions.",
      confidence: 0.18,
      coverage_alpha: alpha,
      retained_chunks: [],
      dropped_chunks: [
        {
          chunk_id: "chunk-901",
          rule_id: "A.1.1.1",
          score: 0.31,
          reason: `Score 0.31 below conformal cutoff (${(1 - calibration.q_hat).toFixed(2)})`,
        },
      ],
      claims: [
        {
          claim_id: "claim-901",
          text: "PLACEHOLDER: No rulebook clause passed conformal retention for this query.",
          status: "dropped",
          support_score: 0.18,
          source_chunk_ids: [],
        },
      ],
      calibration,
    };
  }

  const abstained = alpha > matched.abstainAboveAlpha;
  const scoreCutoff = Math.min(0.95, 0.55 + alpha * 1.1);

  const retainedChunks: RetainedChunk[] = [];
  const droppedChunks: DroppedChunk[] = [];

  for (const chunk of matched.baseChunks) {
    if (!abstained && chunk.score >= scoreCutoff) {
      retainedChunks.push(chunk);
    } else {
      droppedChunks.push({
        chunk_id: chunk.chunk_id,
        rule_id: chunk.rule_id,
        score: chunk.score,
        reason: abstained
          ? "Abstained: insufficient conformal quorum"
          : `Score ${chunk.score.toFixed(2)} below cutoff ${scoreCutoff.toFixed(2)}`,
      });
    }
  }

  const retainedRuleIds = new Set(retainedChunks.map((c) => c.rule_id));

  const claims: Claim[] = [];
  const citedRuleIds = new Set<string>();

  for (const cl of matched.supportedClaims) {
    const isSupported = !abstained && retainedRuleIds.has(cl.rule_id);
    claims.push({
      claim_id: cl.claim_id,
      text: cl.text,
      status: isSupported ? "supported" : "dropped",
      support_score: isSupported ? cl.support_score : Number((cl.support_score * 0.35).toFixed(2)),
      source_chunk_ids: isSupported ? cl.source_chunk_ids : [],
    });
    if (isSupported) {
      citedRuleIds.add(cl.rule_id);
    }
  }

  for (const dropped of matched.droppedClaims) {
    claims.push(dropped);
  }

  const confidence = abstained
    ? Math.max(0.12, Number((matched.baseConfidence - 0.55).toFixed(2)))
    : Number(Math.max(0.65, matched.baseConfidence - alpha * 0.25).toFixed(2));

  return {
    answer: matched.buildAnswer(alpha, abstained),
    cited_rule_ids: Array.from(citedRuleIds),
    abstained,
    abstain_reason: abstained ? matched.abstainReason : null,
    confidence,
    coverage_alpha: alpha,
    retained_chunks: retainedChunks,
    dropped_chunks: droppedChunks.slice(0, 20),
    claims,
    calibration,
  };
}
