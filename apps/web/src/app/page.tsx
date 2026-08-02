import { ValuationDashboard } from "@/components/ValuationDashboard";
import { DEMO_PLAYER } from "@/lib/demo-data";

export default function HomePage() {
  // Server Component: static demo data avoids free-tier API chatter on first paint.
  const player = DEMO_PLAYER;

  return (
    <main className="mx-auto max-w-3xl px-6 py-16 sm:py-24">
      <header className="mb-12">
        <p className="font-display text-2xl text-pitch-700">TTV</p>
        <p className="mt-2 max-w-xl text-pitch-700">
          True Transfer Value — sporting performance, commercial uplift, and
          confidence-banded full valuation.
        </p>
      </header>
      <ValuationDashboard player={player} />
    </main>
  );
}
