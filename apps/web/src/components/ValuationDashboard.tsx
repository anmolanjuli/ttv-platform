"use client";

import { useState } from "react";

import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { PlayerCard } from "@/components/PlayerCard";
import { ValuationBreakdown } from "@/components/ValuationBreakdown";
import { ValuationToggle } from "@/components/ValuationToggle";
import type { PlayerValuation, ValuationMode } from "@/lib/types";

interface Props {
  player: PlayerValuation;
}

export function ValuationDashboard({ player }: Props) {
  const [mode, setMode] = useState<ValuationMode>("sporting");

  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <ValuationToggle mode={mode} onChange={setMode} />
        <ConfidenceBadge
          tier={player.confidenceTier}
          confidenceScore={player.confidenceScore}
          marginAbsolute={player.confidenceIntervalMargin}
        />
      </div>
      <PlayerCard player={player} mode={mode} />
      <ValuationBreakdown factors={player.factors} />
    </div>
  );
}
