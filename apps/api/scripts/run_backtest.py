"""Run §4 back-test: predict TTV, compute MAPE, log outliers.

Usage:
  cd apps/api
  python -m scripts.run_backtest
  python -m scripts.run_backtest --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.backtest.metrics import (  # noqa: E402
    MAPE_TARGET_MEN,
    MAPE_TARGET_WOMEN,
    TransferObservation,
    absolute_percentage_error,
    evaluate_mape,
)
from app.engine.calculator import calculate_sporting_ttv  # noqa: E402
from scripts.benchmark_fixtures import BENCHMARK_PLAYERS  # noqa: E402


def predict_observations() -> list[TransferObservation]:
    """Calculate sporting TTV for each benchmark transfer."""
    observations: list[TransferObservation] = []
    for bp in BENCHMARK_PLAYERS:
        result = calculate_sporting_ttv(bp.valuation)
        observations.append(
            TransferObservation(
                player_key=bp.key,
                gender=bp.gender,
                actual_fee=bp.actual_fee,
                predicted_ttv=result.sporting_ttv,
                transfer_date=bp.transfer_date,
                window_close_date=bp.window_close_date,
                league=bp.league,
            )
        )
    return observations


def format_report(observations: list[TransferObservation]) -> dict:
    men = evaluate_mape(observations, cohort="male")
    women = evaluate_mape(observations, cohort="female")
    overall = evaluate_mape(observations, cohort="all")

    detail = []
    for obs in observations:
        ape = absolute_percentage_error(obs.actual_fee, obs.predicted_ttv)
        detail.append(
            {
                "player_key": obs.player_key,
                "league": obs.league,
                "gender": obs.gender,
                "actual_fee": round(obs.actual_fee, 2),
                "predicted_ttv": round(obs.predicted_ttv, 2),
                "ape_pct": round(ape, 2),
                "transfer_date": obs.transfer_date.isoformat(),
                "window_close_date": obs.window_close_date.isoformat(),
            }
        )

    return {
        "targets": {"male_mape_max": MAPE_TARGET_MEN, "female_mape_max": MAPE_TARGET_WOMEN},
        "male": {
            "n": men.n,
            "mape": round(men.mape, 3),
            "excluded_deadline": men.excluded_deadline,
            "meets_target": men.meets_target,
            "outliers": [o.player_key for o in men.outliers],
        },
        "female": {
            "n": women.n,
            "mape": round(women.mape, 3),
            "excluded_deadline": women.excluded_deadline,
            "meets_target": women.meets_target,
            "outliers": [o.player_key for o in women.outliers],
        },
        "all_eligible": {
            "n": overall.n,
            "mape": round(overall.mape, 3),
            "excluded_deadline": overall.excluded_deadline,
        },
        "transfers": detail,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TTV back-test (MAPE §4)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    observations = predict_observations()
    report = format_report(observations)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("TTV Back-Test Report (deadline-day +/-2 excluded)")
        print(
            f"  Men:    MAPE={report['male']['mape']:.2f}% "
            f"(n={report['male']['n']}, target<={MAPE_TARGET_MEN}%) "
            f"pass={report['male']['meets_target']} "
            f"excluded={report['male']['excluded_deadline']}"
        )
        print(
            f"  Women:  MAPE={report['female']['mape']:.2f}% "
            f"(n={report['female']['n']}, target<={MAPE_TARGET_WOMEN}%) "
            f"pass={report['female']['meets_target']} "
            f"excluded={report['female']['excluded_deadline']}"
        )
        if report["male"]["outliers"] or report["female"]["outliers"]:
            print(
                "  Outliers (APE>=25%):",
                report["male"]["outliers"] + report["female"]["outliers"],
            )
        for row in report["transfers"]:
            print(
                f"  - {row['player_key']}: actual={row['actual_fee']:,.0f} "
                f"ttv={row['predicted_ttv']:,.0f} ape={row['ape_pct']:.1f}%"
            )

    # Non-zero exit if cohort targets missed (useful in CI)
    ok = report["male"]["meets_target"] and report["female"]["meets_target"]
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
