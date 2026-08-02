"""Pydantic v2 models for TTV v3.0 valuation inputs and outputs.

Formulas reference TTV Technical Spec v3.0 §§2.1–2.8.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class PositionGroup(str, Enum):
    """Coarse group selecting defender vs attacker weight tables (§2.1)."""

    DEFENDER = "defender"
    ATTACKER = "attacker"


class RecurrenceKind(str, Enum):
    """Medical recurrence multipliers (§2.4)."""

    STANDARD = "standard"  # 1.0x
    MUSCLE = "muscle"  # 1.5x
    SAME_BODY_PART = "same_body_part"  # 1.25x
    CHRONIC = "chronic"  # 2.0x


class DefenderMetricsPer90(BaseModel):
    """Defender per-90 metrics for positional scoring (§2.1)."""

    blocks: float = Field(ge=0)
    interceptions: float = Field(ge=0)
    pass_pct: float = Field(ge=0, le=100, description="Pass completion %")
    prog_passes_carries: float = Field(ge=0)
    clean_sheet: float = Field(ge=0, le=1, description="Clean-sheet rate 0–1")
    aerials: float = Field(ge=0)
    dribbled_past: float = Field(ge=0)
    errors: float = Field(ge=0)
    cards: float = Field(ge=0)
    dispossessions: float = Field(ge=0)


class AttackerMetricsPer90(BaseModel):
    """Attacker per-90 metrics for positional scoring (§2.1)."""

    goals_assists: float = Field(ge=0)
    xg_xa: float = Field(ge=0)
    dribbles: float = Field(ge=0)
    key_passes: float = Field(ge=0)
    pressing: float = Field(ge=0)
    big_chances_missed: float = Field(ge=0)
    penalty_misses: float = Field(ge=0)
    tackle_takeon_loss: float = Field(ge=0)
    misplaced_passes: float = Field(ge=0)


class EarlyTraitIndexInput(BaseModel):
    """Component scores for ETI (§2.3). Each score is on [0, 1]."""

    debut_score: float = Field(ge=0, le=1)
    games_score: float = Field(ge=0, le=1)
    intl_debut_score: float = Field(ge=0, le=1)
    intl_games_score: float = Field(ge=0, le=1)


class MedicalInput(BaseModel):
    """Injury burden for medical discount (§2.4)."""

    days_injured: float = Field(ge=0, description="Days injured over the lookback window")
    recurrence: RecurrenceKind = RecurrenceKind.STANDARD


class ContractInput(BaseModel):
    """Contract remaining term (§2.6)."""

    remaining_months: int = Field(ge=0)


class MarketInput(BaseModel):
    """Buyer wealth context for market adjuster (§2.7)."""

    buyer_revenue: float = Field(gt=0)
    average_revenue_league: float = Field(gt=0)


class ValuationRequest(BaseModel):
    """Full input payload for sporting TTV calculation (§§2.1–2.8)."""

    position_group: PositionGroup
    defender_metrics: DefenderMetricsPer90 | None = None
    attacker_metrics: AttackerMetricsPer90 | None = None
    league_value_anchor: float = Field(
        gt=0,
        description="Monetary anchor (e.g. EUR) scaling positional score to currency",
    )
    age: int = Field(ge=15, le=45)
    yoy_performance_gain: float | None = Field(
        default=None,
        description="YoY performance change as a fraction (e.g. 0.15 = +15%)",
    )
    eti: EarlyTraitIndexInput
    medical: MedicalInput
    secondary_position_count: int = Field(
        ge=0,
        description="Count of secondary positions for Versatility VM (§2.5)",
    )
    human_index_score: float = Field(
        ge=0,
        le=1,
        description="Pre-scored Human Index soft factor on [0, 1] (§2.5)",
    )
    contract: ContractInput
    market: MarketInput
    algorithm_version: Literal["v3.0"] = "v3.0"

    @model_validator(mode="after")
    def _require_metrics_for_position_group(self) -> ValuationRequest:
        if self.position_group == PositionGroup.DEFENDER and self.defender_metrics is None:
            raise ValueError("defender_metrics required when position_group=defender")
        if self.position_group == PositionGroup.ATTACKER and self.attacker_metrics is None:
            raise ValueError("attacker_metrics required when position_group=attacker")
        return self


class FactorBreakdown(BaseModel):
    """Intermediate factor values applied in the sporting TTV pipeline."""

    positional_score: float
    positional_base: float
    age_multiplier: float
    eti: float
    medical_discount: float
    versatility_vm: float
    human_index: float
    contract_factor: float
    market_adjuster: float
    buyer_wealth_bias: float


class ValuationResponse(BaseModel):
    """Calculated sporting TTV and factor audit trail."""

    sporting_ttv: float
    algorithm_version: Literal["v3.0"] = "v3.0"
    factors: FactorBreakdown
