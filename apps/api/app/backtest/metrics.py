"""Back-testing metrics (TTV Technical Spec v3.0 §4)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Literal, Sequence

GenderCohort = Literal["male", "female"]

MAPE_TARGET_MEN = 12.0
MAPE_TARGET_WOMEN = 18.0
DEADLINE_EXCLUSION_DAYS = 2


@dataclass(frozen=True)
class TransferObservation:
    """One historical transfer used for back-testing."""

    player_key: str
    gender: GenderCohort
    actual_fee: float
    predicted_ttv: float
    transfer_date: date
    window_close_date: date
    league: str


@dataclass(frozen=True)
class MapeResult:
    cohort: GenderCohort | Literal["all"]
    n: int
    mape: float
    excluded_deadline: int
    outliers: tuple[TransferObservation, ...]
    meets_target: bool
    target: float


def is_deadline_day_transfer(
    transfer_date: date,
    window_close_date: date,
    *,
    window_days: int = DEADLINE_EXCLUSION_DAYS,
) -> bool:
    """True when transfer falls within ±window_days of window close."""
    return abs((transfer_date - window_close_date).days) <= window_days


def absolute_percentage_error(actual_fee: float, predicted_ttv: float) -> float:
    """Single-observation APE as a percent: |A − P| / A × 100."""
    if actual_fee <= 0:
        raise ValueError("actual_fee must be > 0 for MAPE")
    return abs(actual_fee - predicted_ttv) / actual_fee * 100.0


def mean_absolute_percentage_error(
    actuals: Sequence[float], predictions: Sequence[float]
) -> float:
    """MAPE = (1/n) Σ |Actual − TTV| / Actual × 100."""
    if len(actuals) != len(predictions):
        raise ValueError("actuals and predictions length mismatch")
    if not actuals:
        raise ValueError("cannot compute MAPE on empty sample")
    total = sum(
        absolute_percentage_error(a, p) for a, p in zip(actuals, predictions)
    )
    return total / len(actuals)


def filter_eligible(
    observations: Iterable[TransferObservation],
) -> tuple[list[TransferObservation], list[TransferObservation]]:
    """Split into (eligible, deadline_excluded) cohorts."""
    eligible: list[TransferObservation] = []
    excluded: list[TransferObservation] = []
    for obs in observations:
        if is_deadline_day_transfer(obs.transfer_date, obs.window_close_date):
            excluded.append(obs)
        else:
            eligible.append(obs)
    return eligible, excluded


def mape_target_for(gender: GenderCohort) -> float:
    return MAPE_TARGET_MEN if gender == "male" else MAPE_TARGET_WOMEN


def evaluate_mape(
    observations: Sequence[TransferObservation],
    *,
    cohort: GenderCohort | Literal["all"] = "all",
    outlier_ape_threshold: float = 25.0,
) -> MapeResult:
    """Compute MAPE after excluding deadline-day transfers (±2 days)."""
    scoped = (
        list(observations)
        if cohort == "all"
        else [o for o in observations if o.gender == cohort]
    )
    eligible, excluded = filter_eligible(scoped)
    if cohort == "female":
        target = MAPE_TARGET_WOMEN
    else:
        target = MAPE_TARGET_MEN

    if not eligible:
        return MapeResult(
            cohort=cohort,
            n=0,
            mape=0.0,
            excluded_deadline=len(excluded),
            outliers=(),
            meets_target=False,
            target=target,
        )

    mape = mean_absolute_percentage_error(
        [o.actual_fee for o in eligible],
        [o.predicted_ttv for o in eligible],
    )
    outliers = tuple(
        o
        for o in eligible
        if absolute_percentage_error(o.actual_fee, o.predicted_ttv)
        >= outlier_ape_threshold
    )
    return MapeResult(
        cohort=cohort,
        n=len(eligible),
        mape=mape,
        excluded_deadline=len(excluded),
        outliers=outliers,
        meets_target=mape <= target,
        target=target,
    )


def window_close_for_summer(year: int) -> date:
    return date(year, 8, 31)


def window_close_for_winter(year: int) -> date:
    return date(year, 1, 31)
