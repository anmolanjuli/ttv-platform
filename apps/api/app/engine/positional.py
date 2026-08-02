"""Positional per-90 scoring (§2.1) — defender and attacker weight tables.

Weights are applied as signed coefficients to per-90 (or rate) metrics.
Positive impacts increase the score; negative impacts decrease it.
"""

from __future__ import annotations

from app.schemas.valuation import (
    AttackerMetricsPer90,
    DefenderMetricsPer90,
    PositionGroup,
)

# Defender weights (§2.1) — positive / negative impacts
DEFENDER_WEIGHTS: dict[str, float] = {
    "blocks": 0.15,
    "interceptions": 0.20,
    "pass_pct": 0.15,
    "prog_passes_carries": 0.15,
    "clean_sheet": 0.10,
    "aerials": 0.10,
    "dribbled_past": -0.20,
    "errors": -0.15,
    "cards": -0.10,
    "dispossessions": -0.10,
}

# Attacker weights (§2.1) — positive / negative impacts
ATTACKER_WEIGHTS: dict[str, float] = {
    "goals_assists": 0.20,
    "xg_xa": 0.20,
    "dribbles": 0.15,
    "key_passes": 0.15,
    "pressing": 0.10,
    "big_chances_missed": -0.20,
    "penalty_misses": -0.15,
    "tackle_takeon_loss": -0.15,
    "misplaced_passes": -0.10,
}


def _weighted_sum(metrics: dict[str, float], weights: dict[str, float]) -> float:
    """Σ (weight_i × metric_i) over the positional weight table."""
    return sum(weights[key] * metrics[key] for key in weights)


def score_defender(metrics: DefenderMetricsPer90) -> float:
    """Compute defender positional score from per-90 metrics.

    Pass % is stored 0–100; it is scaled to 0–1 before weighting so its
    +15% contribution is commensurate with rate/count metrics.
    """
    values = {
        "blocks": metrics.blocks,
        "interceptions": metrics.interceptions,
        "pass_pct": metrics.pass_pct / 100.0,
        "prog_passes_carries": metrics.prog_passes_carries,
        "clean_sheet": metrics.clean_sheet,
        "aerials": metrics.aerials,
        "dribbled_past": metrics.dribbled_past,
        "errors": metrics.errors,
        "cards": metrics.cards,
        "dispossessions": metrics.dispossessions,
    }
    return _weighted_sum(values, DEFENDER_WEIGHTS)


def score_attacker(metrics: AttackerMetricsPer90) -> float:
    """Compute attacker positional score from per-90 metrics."""
    values = {
        "goals_assists": metrics.goals_assists,
        "xg_xa": metrics.xg_xa,
        "dribbles": metrics.dribbles,
        "key_passes": metrics.key_passes,
        "pressing": metrics.pressing,
        "big_chances_missed": metrics.big_chances_missed,
        "penalty_misses": metrics.penalty_misses,
        "tackle_takeon_loss": metrics.tackle_takeon_loss,
        "misplaced_passes": metrics.misplaced_passes,
    }
    return _weighted_sum(values, ATTACKER_WEIGHTS)


def positional_score(
    position_group: PositionGroup,
    *,
    defender_metrics: DefenderMetricsPer90 | None = None,
    attacker_metrics: AttackerMetricsPer90 | None = None,
) -> float:
    """Dispatch to the defender or attacker weight table (§2.1)."""
    if position_group == PositionGroup.DEFENDER:
        if defender_metrics is None:
            raise ValueError("defender_metrics is required for defender scoring")
        return score_defender(defender_metrics)
    if attacker_metrics is None:
        raise ValueError("attacker_metrics is required for attacker scoring")
    return score_attacker(attacker_metrics)
