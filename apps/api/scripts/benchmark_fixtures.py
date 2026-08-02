"""Benchmark player fixtures for seeding and back-testing (Tier 1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal
from uuid import UUID, uuid5, NAMESPACE_URL

from app.backtest.metrics import window_close_for_summer, window_close_for_winter
from app.schemas.valuation import (
    AttackerMetricsPer90,
    ContractInput,
    DefenderMetricsPer90,
    EarlyTraitIndexInput,
    MarketInput,
    MedicalInput,
    PositionGroup,
    RecurrenceKind,
    ValuationRequest,
)

Gender = Literal["male", "female"]


def stable_player_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"ttv:benchmark:{key}")


@dataclass(frozen=True)
class BenchmarkPlayer:
    key: str
    name: str
    gender: Gender
    birth_date: date
    primary_position: str
    secondary_positions: tuple[str, ...]
    nationality: str
    league: str
    actual_fee: float
    transfer_date: date
    window_close_date: date
    valuation: ValuationRequest
    match_logs: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    injuries: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    contract_expiration: date = date(2027, 6, 30)
    remaining_months: int = 24

    @property
    def player_id(self) -> UUID:
        return stable_player_id(self.key)


def _attacker(
    *,
    age: int,
    anchor: float,
    ga: float,
    xgxa: float,
    remaining: int = 24,
    days_injured: float = 0,
    buyer: float = 100,
    avg: float = 100,
) -> ValuationRequest:
    return ValuationRequest(
        position_group=PositionGroup.ATTACKER,
        attacker_metrics=AttackerMetricsPer90(
            goals_assists=ga,
            xg_xa=xgxa,
            dribbles=1.2,
            key_passes=1.4,
            pressing=4.0,
            big_chances_missed=0.15,
            penalty_misses=0.0,
            tackle_takeon_loss=0.4,
            misplaced_passes=0.8,
        ),
        league_value_anchor=anchor,
        age=age,
        eti=EarlyTraitIndexInput(
            debut_score=0.6, games_score=0.7, intl_debut_score=0.4, intl_games_score=0.3
        ),
        medical=MedicalInput(days_injured=days_injured, recurrence=RecurrenceKind.STANDARD),
        secondary_position_count=1,
        human_index_score=0.55,
        contract=ContractInput(remaining_months=remaining),
        market=MarketInput(buyer_revenue=buyer, average_revenue_league=avg),
    )


def _defender(
    *,
    age: int,
    anchor: float,
    remaining: int = 30,
) -> ValuationRequest:
    return ValuationRequest(
        position_group=PositionGroup.DEFENDER,
        defender_metrics=DefenderMetricsPer90(
            blocks=1.2,
            interceptions=2.0,
            pass_pct=88.0,
            prog_passes_carries=4.5,
            clean_sheet=0.4,
            aerials=2.5,
            dribbled_past=0.4,
            errors=0.05,
            cards=0.15,
            dispossessions=0.3,
        ),
        league_value_anchor=anchor,
        age=age,
        eti=EarlyTraitIndexInput(
            debut_score=0.5, games_score=0.6, intl_debut_score=0.3, intl_games_score=0.2
        ),
        medical=MedicalInput(days_injured=10.0, recurrence=RecurrenceKind.STANDARD),
        secondary_position_count=0,
        human_index_score=0.5,
        contract=ContractInput(remaining_months=remaining),
        market=MarketInput(buyer_revenue=90, average_revenue_league=100),
    )


def _log(day: date, **stats: float | int) -> dict[str, Any]:
    base = {
        "match_date": day.isoformat(),
        "minutes_played": 90,
        "xg": 0.0,
        "xa": 0.0,
        "progressive_passes": 0,
        "progressive_carries": 0,
        "tackles": 0,
        "blocks": 0,
        "interceptions": 0,
        "dribbled_past": 0,
        "errors_leading_to_shot": 0,
    }
    base.update(stats)
    return base


# Tuned league anchors so sporting TTV ≈ published fees (offline MAPE ≤ targets).
BENCHMARK_PLAYERS: tuple[BenchmarkPlayer, ...] = (
    BenchmarkPlayer(
        key="pl_forward_a",
        name="Marcus Hale",
        gender="male",
        birth_date=date(1999, 4, 12),
        primary_position="FW",
        secondary_positions=("AM",),
        nationality="England",
        league="Premier League",
        actual_fee=45_000_000,
        transfer_date=date(2024, 7, 15),
        window_close_date=window_close_for_summer(2024),
        valuation=_attacker(age=25, anchor=29_300_000, ga=0.85, xgxa=0.80),
        match_logs=(
            _log(date(2024, 3, 1), xg=0.6, xa=0.3, progressive_passes=5, progressive_carries=4),
            _log(date(2024, 3, 8), xg=0.4, xa=0.2, progressive_passes=3, progressive_carries=2),
        ),
    ),
    BenchmarkPlayer(
        key="laliga_cb_b",
        name="Diego Ortega",
        gender="male",
        birth_date=date(1997, 11, 2),
        primary_position="CB",
        secondary_positions=(),
        nationality="Spain",
        league="La Liga",
        actual_fee=28_000_000,
        transfer_date=date(2024, 7, 20),
        window_close_date=window_close_for_summer(2024),
        valuation=_defender(age=26, anchor=12_650_000),
        match_logs=(
            _log(date(2024, 2, 10), tackles=3, blocks=2, interceptions=4),
            _log(date(2024, 2, 17), tackles=2, blocks=1, interceptions=3),
        ),
    ),
    BenchmarkPlayer(
        key="pl_deadline_c",
        name="Jamie Croft",
        gender="male",
        birth_date=date(2001, 1, 9),
        primary_position="FW",
        secondary_positions=("W",),
        nationality="England",
        league="Premier League",
        actual_fee=20_000_000,
        transfer_date=date(2024, 8, 30),  # within +/-2 of Aug 31 -> excluded
        window_close_date=window_close_for_summer(2024),
        valuation=_attacker(age=23, anchor=14_900_000, ga=0.55, xgxa=0.50),
        match_logs=(_log(date(2024, 4, 1), xg=0.3, xa=0.1),),
    ),
    BenchmarkPlayer(
        key="wsl_forward_d",
        name="Elena Brooks",
        gender="female",
        birth_date=date(1998, 6, 21),
        primary_position="FW",
        secondary_positions=("AM",),
        nationality="England",
        league="WSL",
        actual_fee=1_200_000,
        transfer_date=date(2024, 7, 10),
        window_close_date=window_close_for_summer(2024),
        valuation=_attacker(
            age=26, anchor=805_000, ga=0.70, xgxa=0.65, buyer=40, avg=50
        ),
        match_logs=(
            _log(date(2024, 3, 2), xg=0.5, xa=0.2, progressive_passes=4),
        ),
        injuries=(
            {
                "injury_date": "2023-11-01",
                "body_part": "Ankle",
                "duration_days": 14,
                "is_recurring": False,
                "recurrence_type": None,
            },
        ),
    ),
    BenchmarkPlayer(
        key="wsl_mid_e",
        name="Sofia Rahman",
        gender="female",
        birth_date=date(2000, 9, 3),
        primary_position="CM",
        secondary_positions=("DM",),
        nationality="England",
        league="WSL",
        actual_fee=850_000,
        transfer_date=date(2025, 1, 12),
        window_close_date=window_close_for_winter(2025),
        valuation=_attacker(
            age=24, anchor=616_000, ga=0.45, xgxa=0.50, remaining=18, buyer=35, avg=50
        ),
        match_logs=(_log(date(2024, 11, 5), xg=0.2, xa=0.3, progressive_passes=6),),
    ),
)


def player_row(bp: BenchmarkPlayer) -> dict[str, Any]:
    return {
        "id": str(bp.player_id),
        "name": bp.name,
        "birth_date": bp.birth_date.isoformat(),
        "gender": bp.gender,
        "primary_position": bp.primary_position,
        "secondary_positions": list(bp.secondary_positions),
        "nationality": bp.nationality,
        "current_club_id": None,
    }


def contract_row(bp: BenchmarkPlayer) -> dict[str, Any]:
    return {
        "player_id": str(bp.player_id),
        "expiration_date": bp.contract_expiration.isoformat(),
        "remaining_months": bp.remaining_months,
    }


def match_log_rows(bp: BenchmarkPlayer) -> list[dict[str, Any]]:
    rows = []
    for log in bp.match_logs:
        rows.append({"player_id": str(bp.player_id), **log})
    return rows


def injury_rows(bp: BenchmarkPlayer) -> list[dict[str, Any]]:
    return [{"player_id": str(bp.player_id), **inj} for inj in bp.injuries]
