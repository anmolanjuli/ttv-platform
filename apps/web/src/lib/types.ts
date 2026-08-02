export type ConfidenceTier = "high" | "medium" | "estimate";

export type ValuationMode = "sporting" | "full";

export interface FactorBreakdown {
  positional_score: number;
  positional_base: number;
  age_multiplier: number;
  eti: number;
  medical_discount: number;
  versatility_vm: number;
  human_index: number;
  contract_factor: number;
  market_adjuster: number;
  buyer_wealth_bias: number;
}

export interface PlayerValuation {
  id: string;
  name: string;
  primaryPosition: string;
  currentClub: string;
  nationality: string;
  sportingTtv: number;
  commercialTtv: number;
  fullTtv: number;
  confidenceScore: number;
  confidenceTier: ConfidenceTier;
  marginPct: number;
  confidenceIntervalMargin: number;
  factors: FactorBreakdown;
}

/** Tier margins per TTV v3.0 §7 */
export const TIER_MARGIN: Record<ConfidenceTier, number> = {
  high: 0.08,
  medium: 0.15,
  estimate: 0.25,
};

export function formatEur(value: number): string {
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(value);
}
