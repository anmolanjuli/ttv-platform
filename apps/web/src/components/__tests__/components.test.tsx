import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";

import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { PlayerCard } from "@/components/PlayerCard";
import { ValuationBreakdown } from "@/components/ValuationBreakdown";
import { ValuationToggle } from "@/components/ValuationToggle";
import { DEMO_PLAYER } from "@/lib/demo-data";
import { TIER_MARGIN, formatEur } from "@/lib/types";

describe("TTV UI components", () => {
  it("renders confidence tiers with correct margins", () => {
    render(
      <ConfidenceBadge tier="high" confidenceScore={0.92} marginAbsolute={1e6} />
    );
    expect(screen.getByTestId("confidence-badge").textContent).toMatch(/High/);
    expect(screen.getByTestId("confidence-badge").textContent).toMatch(/±8%/);
    expect(TIER_MARGIN.medium).toBe(0.15);
    expect(TIER_MARGIN.estimate).toBe(0.25);
  });

  it("shows sporting or full valuation on PlayerCard", () => {
    const { rerender } = render(
      <PlayerCard player={DEMO_PLAYER} mode="sporting" />
    );
    expect(screen.getByTestId("player-card").textContent).toContain(
      formatEur(DEMO_PLAYER.sportingTtv)
    );
    rerender(<PlayerCard player={DEMO_PLAYER} mode="full" />);
    expect(screen.getByTestId("player-card").textContent).toContain(
      formatEur(DEMO_PLAYER.fullTtv)
    );
  });

  it("lists required factor breakdown rows", () => {
    render(<ValuationBreakdown factors={DEMO_PLAYER.factors} />);
    const text = screen.getByTestId("valuation-breakdown").textContent ?? "";
    for (const label of [
      "Positional Score",
      "Age Factor",
      "ETI",
      "Medical Discount",
      "Contract Factor",
      "Market Adjuster",
    ]) {
      expect(text).toContain(label);
    }
  });

  it("exposes sporting/full toggle buttons", () => {
    render(<ValuationToggle mode="sporting" onChange={() => undefined} />);
    const toggle = screen.getByTestId("valuation-toggle");
    expect(toggle.textContent).toContain("Sporting TTV");
    expect(toggle.textContent).toContain("Full Valuation");
  });
});
