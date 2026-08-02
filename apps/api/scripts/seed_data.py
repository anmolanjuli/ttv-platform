"""Seed Supabase with Tier-1 benchmark players (PL, La Liga, WSL).

Usage:
  cd apps/api
  python -m scripts.seed_data              # requires SUPABASE_URL + KEY
  python -m scripts.seed_data --dry-run    # print payloads only
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

# Allow `python scripts/seed_data.py` from apps/api
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.benchmark_fixtures import (  # noqa: E402
    BENCHMARK_PLAYERS,
    contract_row,
    injury_rows,
    match_log_rows,
    player_row,
)


def build_seed_payloads() -> dict[str, list[dict[str, Any]]]:
    players, contracts, logs, injuries = [], [], [], []
    for bp in BENCHMARK_PLAYERS:
        players.append(player_row(bp))
        contracts.append(contract_row(bp))
        logs.extend(match_log_rows(bp))
        injuries.extend(injury_rows(bp))
    return {
        "players": players,
        "contracts": contracts,
        "match_logs": logs,
        "injuries": injuries,
    }


def get_supabase_client() -> Any:
    from supabase import create_client

    url = os.getenv("SUPABASE_URL", "")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY", "")
    if not url or not key:
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_KEY)"
        )
    return create_client(url, key)


def upsert_seed(client: Any, payloads: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    # players first (FK parents)
    for table in ("players", "contracts", "match_logs", "injuries"):
        rows = payloads[table]
        if not rows:
            counts[table] = 0
            continue
        client.table(table).upsert(rows).execute()
        counts[table] = len(rows)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed TTV benchmark data")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print JSON payloads without writing to Supabase",
    )
    args = parser.parse_args(argv)
    payloads = build_seed_payloads()

    print(
        f"Prepared {len(payloads['players'])} players across "
        f"{sorted({p.league for p in BENCHMARK_PLAYERS})}"
    )
    if args.dry_run:
        print(json.dumps(payloads, indent=2, default=str))
        return 0

    client = get_supabase_client()
    counts = upsert_seed(client, payloads)
    print("Seed complete:", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
