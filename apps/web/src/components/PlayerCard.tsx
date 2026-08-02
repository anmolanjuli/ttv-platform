import { formatEur, type PlayerValuation, type ValuationMode } from "@/lib/types";

interface Props {
  player: PlayerValuation;
  mode: ValuationMode;
}

export function PlayerCard({ player, mode }: Props) {
  const value = mode === "sporting" ? player.sportingTtv : player.fullTtv;
  const modeLabel = mode === "sporting" ? "Sporting TTV" : "Full Valuation";

  return (
    <article
      className="w-full"
      data-testid="player-card"
      aria-label={`${player.name} valuation`}
    >
      <p className="text-sm uppercase tracking-[0.2em] text-pitch-500 mb-2">
        {player.nationality} · {player.primaryPosition}
      </p>
      <h1 className="font-display text-4xl sm:text-5xl text-pitch-900 leading-tight">
        {player.name}
      </h1>
      <p className="mt-2 text-pitch-700">{player.currentClub}</p>

      <div className="mt-8">
        <p className="text-sm text-pitch-700">{modeLabel}</p>
        <p className="font-display text-3xl sm:text-4xl text-pitch-900 mt-1">
          {formatEur(value)}
        </p>
        {mode === "full" ? (
          <p className="text-sm text-pitch-700 mt-1">
            Sporting {formatEur(player.sportingTtv)} + Commercial{" "}
            {formatEur(player.commercialTtv)}
          </p>
        ) : null}
      </div>
    </article>
  );
}
