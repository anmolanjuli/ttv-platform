"""Route tests for player detail and calculate endpoints."""

from __future__ import annotations

from datetime import date
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.player_repository import PlayerRepository, set_supabase
from app.services.valuation_service import PlayerValuationService

PLAYER_ID = UUID("11111111-1111-1111-1111-111111111111")


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, store: dict, table: str):
        self.store = store
        self.table = table
        self._filters: list[tuple] = []
        self._limit = None
        self._insert_row = None

    def select(self, *a, **k):
        return self

    def eq(self, col, val):
        self._filters.append((col, val))
        return self

    def order(self, *a, **k):
        return self

    def limit(self, n):
        self._limit = n
        return self

    def insert(self, row):
        self._insert_row = row if isinstance(row, dict) else row[0]
        return self

    def execute(self):
        if self._insert_row is not None:
            row = {**self._insert_row, "id": str(uuid4())}
            self.store.setdefault(self.table, []).append(row)
            return _Result([row])
        rows = list(self.store.get(self.table, []))
        for col, val in self._filters:
            rows = [r for r in rows if str(r.get(col)) == str(val)]
        if self._limit:
            rows = rows[: self._limit]
        return _Result(rows)


class _FakeDB:
    def __init__(self, store: dict):
        self.store = store

    def table(self, name: str) -> _Query:
        return _Query(self.store, name)


def _seed() -> dict:
    return {
        "players": [
            {
                "id": str(PLAYER_ID),
                "name": "Alex Rivera",
                "birth_date": "1998-03-12",
                "gender": "male",
                "primary_position": "FW",
                "secondary_positions": ["AM"],
                "nationality": "Spain",
                "current_club_id": None,
            }
        ],
        "match_logs": [
            {
                "id": str(uuid4()),
                "player_id": str(PLAYER_ID),
                "match_date": "2024-09-01",
                "minutes_played": 90,
                "xg": 0.5,
                "xa": 0.2,
                "progressive_passes": 4,
                "progressive_carries": 3,
                "tackles": 1,
                "blocks": 0,
                "interceptions": 1,
                "dribbled_past": 0,
                "errors_leading_to_shot": 0,
            }
        ],
        "contracts": [
            {
                "id": str(uuid4()),
                "player_id": str(PLAYER_ID),
                "expiration_date": "2027-06-30",
                "remaining_months": 24,
                "updated_at": "2026-01-01T00:00:00Z",
            }
        ],
        "injuries": [],
        "calculated_ttv": [],
    }


def test_get_player_and_calculate():
    store = _seed()
    set_supabase(_FakeDB(store))
    client = TestClient(app)

    res = client.get(f"/v1/players/{PLAYER_ID}")
    assert res.status_code == 200
    body = res.json()
    assert body["player"]["name"] == "Alex Rivera"
    assert len(body["match_logs"]) == 1
    assert body["contract"]["remaining_months"] == 24

    calc = client.post(
        f"/v1/players/{PLAYER_ID}/calculate",
        json={
            "position_group": "attacker",
            "league_value_anchor": 10_000_000,
            "age": 26,
            "eti": {
                "debut_score": 0.5,
                "games_score": 0.5,
                "intl_debut_score": 0.2,
                "intl_games_score": 0.1,
            },
            "market": {"buyer_revenue": 100, "average_revenue_league": 100},
            "data_tier": 1,
            "commercial_ratio": 0.25,
        },
    )
    assert calc.status_code == 200, calc.text
    payload = calc.json()
    assert payload["valuation"]["sporting_ttv"] > 0
    assert payload["valuation"]["full_ttv"] > payload["valuation"]["sporting_ttv"]
    assert payload["valuation"]["confidence_tier"] == "high"
    assert payload["valuation"]["margin_pct"] == 0.08
    assert payload["factors"]["age_multiplier"] > 0
    assert len(store["calculated_ttv"]) == 1

    missing = client.get(f"/v1/players/{uuid4()}")
    assert missing.status_code == 404
    set_supabase(None)


def test_valuation_service_direct():
    store = _seed()
    svc = PlayerValuationService(repo=PlayerRepository(client=_FakeDB(store)))
    detail = svc.get_player_detail(PLAYER_ID)
    assert detail.player.birth_date == date(1998, 3, 12)
