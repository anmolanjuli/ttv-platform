"""Player and persisted valuation response schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.valuation import (
    EarlyTraitIndexInput,
    FactorBreakdown,
    MarketInput,
    PositionGroup,
)


class PlayerProfile(BaseModel):
    id: UUID
    name: str
    birth_date: date
    gender: Literal["male", "female"]
    primary_position: str
    secondary_positions: list[str] = Field(default_factory=list)
    nationality: str
    current_club_id: UUID | None = None


class MatchLogOut(BaseModel):
    id: UUID | None = None
    match_date: date
    minutes_played: int
    xg: float = 0
    xa: float = 0
    progressive_passes: int = 0
    progressive_carries: int = 0
    tackles: int = 0
    blocks: int = 0
    interceptions: int = 0
    dribbled_past: int = 0
    errors_leading_to_shot: int = 0


class ContractOut(BaseModel):
    id: UUID | None = None
    expiration_date: date
    remaining_months: int
    updated_at: datetime | None = None


class InjuryOut(BaseModel):
    id: UUID | None = None
    injury_date: date
    body_part: str
    duration_days: int
    is_recurring: bool = False
    recurrence_type: str | None = None


class CalculatedTTVOut(BaseModel):
    id: UUID | None = None
    player_id: UUID
    sporting_ttv: float
    commercial_ttv: float
    full_ttv: float
    confidence_interval_margin: float
    confidence_score: float
    confidence_tier: Literal["high", "medium", "estimate"]
    margin_pct: float
    algorithm_version: str = "v3.0"
    calculated_at: datetime | None = None
    factors: FactorBreakdown | None = None


class PlayerDetailResponse(BaseModel):
    player: PlayerProfile
    match_logs: list[MatchLogOut] = Field(default_factory=list)
    contract: ContractOut | None = None
    injuries: list[InjuryOut] = Field(default_factory=list)
    latest_valuation: CalculatedTTVOut | None = None


class CalculatePlayerRequest(BaseModel):
    """Calculation inputs not fully derived from stored match/contract rows."""

    position_group: PositionGroup
    league_value_anchor: float = Field(gt=0)
    age: int = Field(ge=15, le=45)
    eti: EarlyTraitIndexInput
    market: MarketInput
    human_index_score: float = Field(ge=0, le=1, default=0.5)
    yoy_performance_gain: float | None = None
    commercial_ratio: float = Field(
        default=0.25,
        ge=0,
        description="Commercial TTV = sporting_ttv × commercial_ratio",
    )
    data_tier: Literal[1, 2, 3] = Field(
        default=2,
        description="1=High ±8%, 2=Medium ±15%, 3=Estimate ±25%",
    )
    pass_pct: float = Field(default=80.0, ge=0, le=100)
    clean_sheet_rate: float = Field(default=0.3, ge=0, le=1)
    aerials_per90: float = Field(default=1.0, ge=0)
    cards_per90: float = Field(default=0.1, ge=0)
    goals_assists_per90: float = Field(default=0.4, ge=0)
    dribbles_per90: float = Field(default=1.0, ge=0)
    key_passes_per90: float = Field(default=1.0, ge=0)
    pressing_per90: float = Field(default=3.0, ge=0)
    big_chances_missed_per90: float = Field(default=0.2, ge=0)
    penalty_misses_per90: float = Field(default=0.0, ge=0)
    tackle_takeon_loss_per90: float = Field(default=0.5, ge=0)
    misplaced_passes_per90: float = Field(default=1.0, ge=0)


class CalculatePlayerResponse(BaseModel):
    valuation: CalculatedTTVOut
    factors: FactorBreakdown
