"use client";

import type { ValuationMode } from "@/lib/types";

interface Props {
  mode: ValuationMode;
  onChange: (mode: ValuationMode) => void;
}

export function ValuationToggle({ mode, onChange }: Props) {
  return (
    <div
      className="inline-flex rounded-md border border-pitch-700/20 bg-ink-50 p-1"
      role="group"
      aria-label="Valuation mode"
      data-testid="valuation-toggle"
    >
      {(
        [
          ["sporting", "Sporting TTV"],
          ["full", "Full Valuation"],
        ] as const
      ).map(([value, label]) => {
        const active = mode === value;
        return (
          <button
            key={value}
            type="button"
            onClick={() => onChange(value)}
            className={
              active
                ? "rounded px-3 py-1.5 text-sm font-medium bg-pitch-700 text-white"
                : "rounded px-3 py-1.5 text-sm font-medium text-pitch-900 hover:bg-pitch-100"
            }
            aria-pressed={active}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}
