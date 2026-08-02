"""Unit tests for TTV v3.0 factor formulas and sporting TTV pipeline."""

from __future__ import annotations

import pytest

from app.engine import factors, positional
from app.engine.calculator import calculate_sporting_ttv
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


def test_defender_positional_weights() -> None:
    """Defender score = Σ signed weights × metrics (pass% scaled 0–1)."""
    metrics = DefenderMetricsPer90(
        blocks=2.0,
        interceptions=3.0,
        pass_pct=80.0,  # → 0.80
        prog_passes_carries=4.0,
        clean_sheet=0.5,
        aerials=2.0,
        dribbled_past=1.0,
        errors=0.5,
        cards=0.2,
        dispossessions=1.0,
    )
    expected = (
        0.15 * 2.0
        + 0.20 * 3.0
        + 0.15 * 0.80
        + 0.15 * 4.0
        + 0.10 * 0.5
        + 0.10 * 2.0
        + (-0.20) * 1.0
        + (-0.15) * 0.5
        + (-0.10) * 0.2
        + (-0.10) * 1.0
    )
    assert positional.score_defender(metrics) == pytest.approx(expected)


def test_attacker_positional_weights() -> None:
    metrics = AttackerMetricsPer90(
        goals_assists=0.8,
        xg_xa=0.7,
        dribbles=2.0,
        key_passes=1.5,
        pressing=5.0,
        big_chances_missed=0.4,
        penalty_misses=0.1,
        tackle_takeon_loss=1.0,
        misplaced_passes=2.0,
    )
    expected = (
        0.20 * 0.8
        + 0.20 * 0.7
        + 0.15 * 2.0
        + 0.15 * 1.5
        + 0.10 * 5.0
        + (-0.20) * 0.4
        + (-0.15) * 0.1
        + (-0.15) * 1.0
        + (-0.10) * 2.0
    )
    assert positional.score_attacker(metrics) == pytest.approx(expected)


def test_eti_formula() -> None:
    """ETI = 1.0 + D×0.4 + G×0.3 + ID×0.2 + IG×0.1."""
    eti = EarlyTraitIndexInput(
        debut_score=1.0,
        games_score=0.5,
        intl_debut_score=0.5,
        intl_games_score=0.0,
    )
    expected = 1.0 + (1.0 * 0.4) + (0.5 * 0.3) + (0.5 * 0.2) + (0.0 * 0.1)
    assert factors.early_trait_index(eti) == pytest.approx(expected)
    assert expected == pytest.approx(1.65)


def test_medical_discount_standard_and_floor() -> None:
    """Discount = 1 − (days/730 × mult); floor 0.60."""
    mild = MedicalInput(days_injured=73.0, recurrence=RecurrenceKind.STANDARD)
    assert factors.medical_discount(mild) == pytest.approx(1.0 - (73.0 / 730.0) * 1.0)

    muscle = MedicalInput(days_injured=100.0, recurrence=RecurrenceKind.MUSCLE)
    assert factors.medical_discount(muscle) == pytest.approx(
        1.0 - (100.0 / 730.0) * 1.5
    )

    chronic_heavy = MedicalInput(days_injured=500.0, recurrence=RecurrenceKind.CHRONIC)
    # Raw would be 1 − (500/730)×2.0 < 0.60 → floored
    assert factors.medical_discount(chronic_heavy) == pytest.approx(0.60)


def test_contract_factor() -> None:
    """When months < 18: 1 − (18 − months)/100; else 1.0."""
    assert factors.contract_factor(18) == pytest.approx(1.0)
    assert factors.contract_factor(24) == pytest.approx(1.0)
    assert factors.contract_factor(12) == pytest.approx(1.0 - (18 - 12) / 100.0)
    assert factors.contract_factor(6) == pytest.approx(0.88)


def test_market_adjuster() -> None:
    """Adjuster = 1 − (buyer_rev / avg_league_rev × 0.15)."""
    buyer, avg = 200.0, 100.0
    bias = buyer / avg
    assert factors.buyer_wealth_bias(buyer, avg) == pytest.approx(2.0)
    assert factors.market_adjuster(buyer, avg) == pytest.approx(1.0 - bias * 0.15)


def test_age_curve_peak_and_late_bloomer() -> None:
    peak = factors.age_curve_multiplier(25)
    assert peak == pytest.approx(1.15)

    young = factors.age_curve_multiplier(20)
    older = factors.age_curve_multiplier(32)
    assert young < peak
    assert older < peak

    base = factors.age_curve_multiplier(28, yoy_performance_gain=0.10)
    boosted = factors.age_curve_multiplier(28, yoy_performance_gain=0.20)
    assert boosted == pytest.approx(base * 1.05)


def test_versatility_and_human_index() -> None:
    assert factors.versatility_vm(0) == pytest.approx(1.0)
    assert factors.versatility_vm(2) == pytest.approx(1.10)
    assert factors.versatility_vm(5) == pytest.approx(1.15)  # capped at 3

    assert factors.human_index(0.0) == pytest.approx(0.90)
    assert factors.human_index(1.0) == pytest.approx(1.10)
    assert factors.human_index(0.5) == pytest.approx(1.00)


def test_sporting_ttv_pipeline_attacker() -> None:
    """End-to-end check that calculator multiplies all factors correctly."""
    request = ValuationRequest(
        position_group=PositionGroup.ATTACKER,
        attacker_metrics=AttackerMetricsPer90(
            goals_assists=1.0,
            xg_xa=1.0,
            dribbles=0.0,
            key_passes=0.0,
            pressing=0.0,
            big_chances_missed=0.0,
            penalty_misses=0.0,
            tackle_takeon_loss=0.0,
            misplaced_passes=0.0,
        ),
        league_value_anchor=10_000_000.0,
        age=25,
        yoy_performance_gain=None,
        eti=EarlyTraitIndexInput(
            debut_score=0.0,
            games_score=0.0,
            intl_debut_score=0.0,
            intl_games_score=0.0,
        ),
        medical=MedicalInput(days_injured=0.0, recurrence=RecurrenceKind.STANDARD),
        secondary_position_count=0,
        human_index_score=0.5,
        contract=ContractInput(remaining_months=24),
        market=MarketInput(buyer_revenue=100.0, average_revenue_league=100.0),
    )

    result = calculate_sporting_ttv(request)

    # positional: 0.20*1 + 0.20*1 = 0.40
    assert result.factors.positional_score == pytest.approx(0.40)
    assert result.factors.age_multiplier == pytest.approx(1.15)
    assert result.factors.eti == pytest.approx(1.0)
    assert result.factors.medical_discount == pytest.approx(1.0)
    assert result.factors.versatility_vm == pytest.approx(1.0)
    assert result.factors.human_index == pytest.approx(1.0)
    assert result.factors.contract_factor == pytest.approx(1.0)
    assert result.factors.market_adjuster == pytest.approx(1.0 - 1.0 * 0.15)

    expected = (
        10_000_000.0
        * 0.40
        * 1.15
        * 1.0
        * 1.0
        * 1.0
        * 1.0
        * 1.0
        * (1.0 - 0.15)
    )
    assert result.sporting_ttv == pytest.approx(expected)
    assert result.algorithm_version == "v3.0"


def test_valuation_request_requires_matching_metrics() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="defender_metrics"):
        ValuationRequest(
            position_group=PositionGroup.DEFENDER,
            league_value_anchor=1.0,
            age=24,
            eti=EarlyTraitIndexInput(
                debut_score=0, games_score=0, intl_debut_score=0, intl_games_score=0
            ),
            medical=MedicalInput(days_injured=0),
            secondary_position_count=0,
            human_index_score=0.5,
            contract=ContractInput(remaining_months=24),
            market=MarketInput(buyer_revenue=1.0, average_revenue_league=1.0),
        )
