"""Unit tests for §4 back-testing MAPE math and deadline-day exclusion."""

from __future__ import annotations

from datetime import date

import pytest

from app.backtest.metrics import (
    DEADLINE_EXCLUSION_DAYS,
    MAPE_TARGET_MEN,
    MAPE_TARGET_WOMEN,
    TransferObservation,
    absolute_percentage_error,
    evaluate_mape,
    filter_eligible,
    is_deadline_day_transfer,
    mean_absolute_percentage_error,
    window_close_for_summer,
)
from scripts.benchmark_fixtures import BENCHMARK_PLAYERS
from scripts.run_backtest import format_report, predict_observations
from scripts.seed_data import build_seed_payloads


def test_mape_formula_exact() -> None:
    """MAPE = (1/n) Σ |A − P| / A × 100."""
    actuals = [100.0, 200.0]
    preds = [90.0, 220.0]
    # |100-90|/100*100 = 10; |200-220|/200*100 = 10; mean = 10
    assert mean_absolute_percentage_error(actuals, preds) == pytest.approx(10.0)
    assert absolute_percentage_error(100.0, 90.0) == pytest.approx(10.0)


def test_mape_rejects_non_positive_actual() -> None:
    with pytest.raises(ValueError):
        absolute_percentage_error(0.0, 10.0)
    with pytest.raises(ValueError):
        mean_absolute_percentage_error([], [])


def test_deadline_day_exclusion_window() -> None:
    close = window_close_for_summer(2024)  # 2024-08-31
    assert DEADLINE_EXCLUSION_DAYS == 2
    assert is_deadline_day_transfer(date(2024, 8, 30), close)
    assert is_deadline_day_transfer(date(2024, 8, 31), close)
    assert is_deadline_day_transfer(date(2024, 9, 2), close)
    assert not is_deadline_day_transfer(date(2024, 8, 28), close)
    assert not is_deadline_day_transfer(date(2024, 7, 15), close)


def test_filter_eligible_drops_deadline_transfers() -> None:
    close = date(2024, 8, 31)
    obs = [
        TransferObservation(
            "ok", "male", 10_000_000, 10_500_000, date(2024, 7, 1), close, "PL"
        ),
        TransferObservation(
            "late", "male", 8_000_000, 20_000_000, date(2024, 8, 30), close, "PL"
        ),
    ]
    eligible, excluded = filter_eligible(obs)
    assert len(eligible) == 1 and eligible[0].player_key == "ok"
    assert len(excluded) == 1 and excluded[0].player_key == "late"

    result = evaluate_mape(obs, cohort="male")
    assert result.n == 1
    assert result.excluded_deadline == 1
    assert result.mape == pytest.approx(5.0)
    assert result.meets_target is True
    assert result.target == MAPE_TARGET_MEN


def test_cohort_targets() -> None:
    assert MAPE_TARGET_MEN == 12.0
    assert MAPE_TARGET_WOMEN == 18.0
    close = date(2024, 8, 31)
    women = [
        TransferObservation(
            "w1", "female", 1_000_000, 1_100_000, date(2024, 7, 1), close, "WSL"
        ),
        TransferObservation(
            "w2", "female", 800_000, 880_000, date(2024, 7, 5), close, "WSL"
        ),
    ]
    res = evaluate_mape(women, cohort="female")
    assert res.mape == pytest.approx(10.0)
    assert res.meets_target is True
    assert res.target == MAPE_TARGET_WOMEN


def test_seed_payload_schema_keys() -> None:
    payloads = build_seed_payloads()
    assert len(payloads["players"]) == len(BENCHMARK_PLAYERS)
    player = payloads["players"][0]
    for key in (
        "id",
        "name",
        "birth_date",
        "gender",
        "primary_position",
        "secondary_positions",
        "nationality",
    ):
        assert key in player
    assert payloads["contracts"]
    assert payloads["match_logs"]
    leagues = {bp.league for bp in BENCHMARK_PLAYERS}
    assert {"Premier League", "La Liga", "WSL"} <= leagues


def test_benchmark_backtest_meets_mape_targets() -> None:
    """Integrated check: calculator + fixtures satisfy §4 MAPE caps."""
    observations = predict_observations()
    # Deadline fixture must be present but excluded from MAPE n
    assert any(o.player_key == "pl_deadline_c" for o in observations)
    men = evaluate_mape(observations, cohort="male")
    women = evaluate_mape(observations, cohort="female")
    assert men.excluded_deadline >= 1
    assert men.n >= 1
    assert women.n >= 1
    assert men.mape <= MAPE_TARGET_MEN
    assert women.mape <= MAPE_TARGET_WOMEN
    assert men.meets_target and women.meets_target

    report = format_report(observations)
    assert report["male"]["meets_target"] is True
    assert report["female"]["meets_target"] is True
