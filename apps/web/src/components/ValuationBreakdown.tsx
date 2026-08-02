import type { FactorBreakdown } from "@/lib/types";

interface Props {
  factors: FactorBreakdown;
}

const ROWS: { key: keyof FactorBreakdown; label: string }[] = [
  { key: "positional_score", label: "Positional Score" },
  { key: "age_multiplier", label: "Age Factor" },
  { key: "eti", label: "ETI" },
  { key: "medical_discount", label: "Medical Discount" },
  { key: "contract_factor", label: "Contract Factor" },
  { key: "market_adjuster", label: "Market Adjuster" },
];

export function ValuationBreakdown({ factors }: Props) {
  return (
    <section
      className="w-full"
      aria-labelledby="breakdown-heading"
      data-testid="valuation-breakdown"
    >
      <h2
        id="breakdown-heading"
        className="font-display text-xl text-pitch-900 mb-4"
      >
        Component breakdown
      </h2>
      <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-3">
        {ROWS.map(({ key, label }) => (
          <div
            key={key}
            className="flex items-baseline justify-between border-b border-pitch-100 pb-2"
          >
            <dt className="text-sm text-pitch-700">{label}</dt>
            <dd className="font-mono text-sm text-ink-900">
              {factors[key].toFixed(3)}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
