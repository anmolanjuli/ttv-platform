"use client";

import type { ConfidenceTier } from "@/lib/types";
import { TIER_MARGIN } from "@/lib/types";

const LABELS: Record<ConfidenceTier, { emoji: string; label: string }> = {
  high: { emoji: "🟢", label: "High" },
  medium: { emoji: "🟡", label: "Medium" },
  estimate: { emoji: "🟠", label: "Estimate" },
};

interface Props {
  tier: ConfidenceTier;
  confidenceScore: number;
  marginAbsolute?: number;
}

export function ConfidenceBadge({
  tier,
  confidenceScore,
  marginAbsolute,
}: Props) {
  const meta = LABELS[tier];
  const pct = Math.round(TIER_MARGIN[tier] * 100);
  const scorePct = Math.round(confidenceScore * 100);

  return (
    <div
      className="inline-flex flex-col gap-1 rounded-md border border-pitch-100 bg-pitch-50 px-3 py-2 text-sm text-pitch-900"
      data-testid="confidence-badge"
    >
      <span className="font-medium">
        {meta.emoji} {meta.label} (±{pct}%)
      </span>
      <span className="text-pitch-700">
        Confidence score {scorePct}%
        {marginAbsolute != null
          ? ` · MoE €${Math.round(marginAbsolute / 1_000_000)}M`
          : null}
      </span>
    </div>
  );
}
