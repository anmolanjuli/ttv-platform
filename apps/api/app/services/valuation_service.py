"""Map Supabase player aggregates into valuation requests and persist TTV."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from app.engine.calculator import calculate_sporting_ttv
from app.schemas.players import (
    CalculatePlayerRequest,
    CalculatePlayerResponse,
    CalculatedTTVOut,
    ContractOut,
    InjuryOut,
    MatchLogOut,
    PlayerDetailResponse,
    PlayerProfile,
)
from app.schemas.valuation import (
    AttackerMetricsPer90,
    ContractInput,
    DefenderMetricsPer90,
    MedicalInput,
    PositionGroup,
    RecurrenceKind,
    ValuationRequest,
)
from app.services.player_repository import PlayerRepository

TIER_MARGIN_PCT: dict[int, float] = {1: 0.08, 2: 0.15, 3: 0.25}
TIER_SCORE: dict[int, float] = {1: 0.92, 2: 0.78, 3: 0.58}
TIER_LABEL: dict[int, Literal["high", "medium", "estimate"]] = {
    1: "high",
    2: "medium",
    3: "estimate",
}


def _per90(total: float, minutes: int) -> float:
    if minutes <= 0:
        return 0.0
    return total * 90.0 / minutes


def _aggregate_minutes(logs: list[dict[str, Any]]) -> int:
    return sum(int(r.get("minutes_played") or 0) for r in logs)


def build_defender_metrics(
    logs: list[dict[str, Any]], extras: CalculatePlayerRequest
) -> DefenderMetricsPer90:
    minutes = _aggregate_minutes(logs)
    return DefenderMetricsPer90(
        blocks=_per90(sum(float(r.get("blocks") or 0) for r in logs), minutes),
        interceptions=_per90(
            sum(float(r.get("interceptions") or 0) for r in logs), minutes
        ),
        pass_pct=extras.pass_pct,
        prog_passes_carries=_per90(
            sum(
                float(r.get("progressive_passes") or 0)
                + float(r.get("progressive_carries") or 0)
                for r in logs
            ),
            minutes,
        ),
        clean_sheet=extras.clean_sheet_rate,
        aerials=extras.aerials_per90,
        dribbled_past=_per90(
            sum(float(r.get("dribbled_past") or 0) for r in logs), minutes
        ),
        errors=_per90(
            sum(float(r.get("errors_leading_to_shot") or 0) for r in logs), minutes
        ),
        cards=extras.cards_per90,
        dispossessions=0.0,
    )


def build_attacker_metrics(
    logs: list[dict[str, Any]], extras: CalculatePlayerRequest
) -> AttackerMetricsPer90:
    minutes = _aggregate_minutes(logs)
    return AttackerMetricsPer90(
        goals_assists=extras.goals_assists_per90,
        xg_xa=_per90(
            sum(float(r.get("xg") or 0) + float(r.get("xa") or 0) for r in logs),
            minutes,
        ),
        dribbles=extras.dribbles_per90,
        key_passes=extras.key_passes_per90,
        pressing=extras.pressing_per90,
        big_chances_missed=extras.big_chances_missed_per90,
        penalty_misses=extras.penalty_misses_per90,
        tackle_takeon_loss=extras.tackle_takeon_loss_per90,
        misplaced_passes=extras.misplaced_passes_per90,
    )


def injuries_to_medical(injuries: list[dict[str, Any]]) -> MedicalInput:
    days = sum(int(i.get("duration_days") or 0) for i in injuries)
    recurrence = RecurrenceKind.STANDARD
    for inj in injuries:
        if inj.get("is_recurring"):
            rtype = str(inj.get("recurrence_type") or "same_site").lower()
            if "chronic" in rtype:
                recurrence = RecurrenceKind.CHRONIC
            elif "muscle" in rtype:
                recurrence = RecurrenceKind.MUSCLE
            else:
                recurrence = RecurrenceKind.SAME_BODY_PART
            break
    return MedicalInput(days_injured=float(days), recurrence=recurrence)


def _tier_from_score(score: float) -> Literal["high", "medium", "estimate"]:
    if score >= 0.85:
        return "high"
    if score >= 0.70:
        return "medium"
    return "estimate"


class PlayerValuationService:
    def __init__(self, repo: PlayerRepository | None = None) -> None:
        self.repo = repo or PlayerRepository()

    def get_player_detail(self, player_id: UUID) -> PlayerDetailResponse:
        raw = self.repo.get_player(player_id)
        if not raw:
            raise LookupError(f"Player {player_id} not found")
        logs = self.repo.list_match_logs(player_id)
        contract = self.repo.get_latest_contract(player_id)
        injuries = self.repo.list_injuries(player_id)
        latest = self.repo.get_latest_valuation(player_id)

        valuation = None
        if latest:
            tier = _tier_from_score(float(latest["confidence_score"]))
            margin_pct = {"high": 0.08, "medium": 0.15, "estimate": 0.25}[tier]
            valuation = CalculatedTTVOut(
                id=latest.get("id"),
                player_id=player_id,
                sporting_ttv=float(latest["sporting_ttv"]),
                commercial_ttv=float(latest["commercial_ttv"]),
                full_ttv=float(latest["full_ttv"]),
                confidence_interval_margin=float(latest["confidence_interval_margin"]),
                confidence_score=float(latest["confidence_score"]),
                confidence_tier=tier,
                margin_pct=margin_pct,
                algorithm_version=latest.get("algorithm_version", "v3.0"),
                calculated_at=latest.get("calculated_at"),
            )

        return PlayerDetailResponse(
            player=PlayerProfile.model_validate(raw),
            match_logs=[MatchLogOut.model_validate(r) for r in logs],
            contract=ContractOut.model_validate(contract) if contract else None,
            injuries=[InjuryOut.model_validate(i) for i in injuries],
            latest_valuation=valuation,
        )

    def calculate_and_persist(
        self, player_id: UUID, body: CalculatePlayerRequest
    ) -> CalculatePlayerResponse:
        detail = self.get_player_detail(player_id)
        logs = [m.model_dump() for m in detail.match_logs]
        remaining = detail.contract.remaining_months if detail.contract else 24
        medical = injuries_to_medical([i.model_dump() for i in detail.injuries])
        secondary = len(detail.player.secondary_positions)

        defender = attacker = None
        if body.position_group == PositionGroup.DEFENDER:
            defender = build_defender_metrics(logs, body)
        else:
            attacker = build_attacker_metrics(logs, body)

        request = ValuationRequest(
            position_group=body.position_group,
            defender_metrics=defender,
            attacker_metrics=attacker,
            league_value_anchor=body.league_value_anchor,
            age=body.age,
            yoy_performance_gain=body.yoy_performance_gain,
            eti=body.eti,
            medical=medical,
            secondary_position_count=secondary,
            human_index_score=body.human_index_score,
            contract=ContractInput(remaining_months=remaining),
            market=body.market,
        )
        result = calculate_sporting_ttv(request)
        sporting = result.sporting_ttv
        commercial = max(0.0, sporting * body.commercial_ratio)
        full = sporting + commercial
        margin_pct = TIER_MARGIN_PCT[body.data_tier]
        score = TIER_SCORE[body.data_tier]
        margin = full * margin_pct

        row = {
            "player_id": str(player_id),
            "sporting_ttv": round(sporting, 2),
            "commercial_ttv": round(commercial, 2),
            "full_ttv": round(full, 2),
            "confidence_interval_margin": round(margin, 2),
            "confidence_score": score,
            "algorithm_version": "v3.0",
        }
        saved = self.repo.insert_valuation(row)
        out = CalculatedTTVOut(
            id=saved.get("id"),
            player_id=player_id,
            sporting_ttv=row["sporting_ttv"],
            commercial_ttv=row["commercial_ttv"],
            full_ttv=row["full_ttv"],
            confidence_interval_margin=row["confidence_interval_margin"],
            confidence_score=score,
            confidence_tier=TIER_LABEL[body.data_tier],
            margin_pct=margin_pct,
            algorithm_version="v3.0",
            calculated_at=saved.get("calculated_at")
            or datetime.now(timezone.utc),
            factors=result.factors,
        )
        return CalculatePlayerResponse(valuation=out, factors=result.factors)
