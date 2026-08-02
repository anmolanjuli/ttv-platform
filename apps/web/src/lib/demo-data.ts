import type { PlayerValuation } from "./types";

/** Static demo payload — Server Component friendly, no live API hit. */
export const DEMO_PLAYER: PlayerValuation = {
  id: "11111111-1111-1111-1111-111111111111",
  name: "Alex Rivera",
  primaryPosition: "Forward",
  currentClub: "Valencia CF",
  nationality: "Spain",
  sportingTtv: 18_400_000,
  commercialTtv: 4_600_000,
  fullTtv: 23_000_000,
  confidenceScore: 0.92,
  confidenceTier: "high",
  marginPct: 0.08,
  confidenceIntervalMargin: 1_840_000,
  factors: {
    positional_score: 0.62,
    positional_base: 6_200_000,
    age_multiplier: 1.15,
    eti: 1.35,
    medical_discount: 0.94,
    versatility_vm: 1.05,
    human_index: 1.0,
    contract_factor: 1.0,
    market_adjuster: 0.85,
    buyer_wealth_bias: 1.0,
  },
};

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
