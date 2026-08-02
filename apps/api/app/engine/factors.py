"""TTV v3.0 adjustment factors (§§2.2–2.7).

Exact formulas from the technical spec — do not alter coefficients.
"""

from __future__ import annotations

from app.schemas.valuation import (
    EarlyTraitIndexInput,
    MedicalInput,
    RecurrenceKind,
)

# Medical recurrence multipliers (§2.4)
RECURRENCE_MULTIPLIERS: dict[RecurrenceKind, float] = {
    RecurrenceKind.STANDARD: 1.0,
    RecurrenceKind.MUSCLE: 1.5,
    RecurrenceKind.SAME_BODY_PART: 1.25,
    RecurrenceKind.CHRONIC: 2.0,
}

MEDICAL_FLOOR = 0.60
LATE_BLOOMER_YOY_THRESHOLD = 0.15
LATE_BLOOMER_BOOST = 1.05

# Human Index maps a [0, 1] soft score onto a narrow multiplier band (§2.5)
HUMAN_INDEX_FLOOR = 0.90
HUMAN_INDEX_SPAN = 0.20

# Versatility VM: +5% per secondary position, capped at three (§2.5)
VM_PER_SECONDARY = 0.05
VM_SECONDARY_CAP = 3


def age_curve_multiplier(age: int, yoy_performance_gain: float | None = None) -> float:
    """Age curve with non-linear decay and late-bloomer boost (§2.2).

    Peak window ages 24–27 at 1.15; rises non-linearly before peak and
    decays non-linearly afterward. Late bloomer: +5% if YoY gain > 15%.
    """
    if age <= 17:
        base = 0.70
    elif age <= 20:
        # 17→20: 0.70 → 1.00
        base = 0.70 + (age - 17) * (0.30 / 3)
    elif age <= 23:
        # 20→23: 1.00 → 1.15
        base = 1.00 + (age - 20) * (0.15 / 3)
    elif age <= 27:
        base = 1.15
    elif age <= 30:
        # 27→30: 1.15 → 0.90
        base = 1.15 - (age - 27) * (0.25 / 3)
    elif age <= 34:
        # 30→34: 0.90 → 0.65
        base = 0.90 - (age - 30) * (0.25 / 4)
    else:
        base = max(0.40, 0.65 - (age - 34) * 0.05)

    if (
        yoy_performance_gain is not None
        and yoy_performance_gain > LATE_BLOOMER_YOY_THRESHOLD
    ):
        base *= LATE_BLOOMER_BOOST
    return base


def early_trait_index(eti: EarlyTraitIndexInput) -> float:
    """Early Trait Index (§2.3).

    ETI = 1.0 + (Debut×0.4) + (Games×0.3) + (Intl_Debut×0.2) + (Intl_Games×0.1)
    """
    return (
        1.0
        + (eti.debut_score * 0.4)
        + (eti.games_score * 0.3)
        + (eti.intl_debut_score * 0.2)
        + (eti.intl_games_score * 0.1)
    )


def medical_discount(medical: MedicalInput) -> float:
    """Medical discount (§2.4), floored at 0.60.

    Discount = 1.0 − (Days_Injured / 730 × Recurrence_Multiplier)
    """
    multiplier = RECURRENCE_MULTIPLIERS[medical.recurrence]
    raw = 1.0 - ((medical.days_injured / 730.0) * multiplier)
    return max(MEDICAL_FLOOR, raw)


def versatility_vm(secondary_position_count: int) -> float:
    """Versatility multiplier VM (§2.5).

    VM = 1.0 + 0.05 × min(secondary_position_count, 3)
    """
    capped = min(max(secondary_position_count, 0), VM_SECONDARY_CAP)
    return 1.0 + (VM_PER_SECONDARY * capped)


def human_index(human_index_score: float) -> float:
    """Human Index multiplier from a [0, 1] soft score (§2.5).

    HI = 0.90 + 0.20 × score  →  range [0.90, 1.10]
    """
    clamped = min(max(human_index_score, 0.0), 1.0)
    return HUMAN_INDEX_FLOOR + (HUMAN_INDEX_SPAN * clamped)


def contract_factor(remaining_months: int) -> float:
    """Contract factor (§2.6).

    When remaining months < 18:
        Factor = 1.0 − (18 − Remaining_Months) / 100
    Otherwise 1.0 (no short-contract discount).
    """
    if remaining_months < 18:
        return 1.0 - ((18 - remaining_months) / 100.0)
    return 1.0


def buyer_wealth_bias(buyer_revenue: float, average_revenue_league: float) -> float:
    """Buyer_Wealth_Bias = Buyer_Revenue / Average_Revenue_League (§2.7)."""
    if average_revenue_league <= 0:
        raise ValueError("average_revenue_league must be > 0")
    return buyer_revenue / average_revenue_league


def market_adjuster(buyer_revenue: float, average_revenue_league: float) -> float:
    """Market adjuster (§2.7).

    Adjuster = 1.0 − (Buyer_Wealth_Bias × 0.15)
    """
    bias = buyer_wealth_bias(buyer_revenue, average_revenue_league)
    return 1.0 - (bias * 0.15)
