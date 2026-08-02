"""Unit tests for ingestion rate limits, transformers, and parsers."""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest

from app.ingestion.apifootball_client import APIFootballClient
from app.ingestion.fbref_scraper import FBrefScraper, parse_fbref_match_log_table
from app.ingestion.rate_limiter import (
    INJURY_TTL,
    SEASONAL_STATS_TTL,
    AsyncRateLimiter,
    DailyQuotaLimiter,
    TTLCache,
    is_fresh,
)
from app.ingestion.sync_service import IngestionSyncService
from app.ingestion.transformer import (
    FBREF_METRIC_MAP,
    map_fbref_keys,
    transform_apifootball_contract,
    transform_apifootball_injury,
    transform_apifootball_player,
    transform_fbref_match_row,
)

SAMPLE_FBREF_HTML = """
<html><body><!--
<table id="matchlogs_all"><thead><tr>
<th>Date</th><th>Min</th><th>xG</th><th>xA</th><th>PrgP</th><th>PrgC</th>
<th>Tkl</th><th>Blocks</th><th>Int</th><th>Lost</th><th>Err</th>
</tr></thead><tbody>
<tr><th>2024-08-17</th><td>90</td><td>0.40</td><td>0.20</td><td>5</td><td>3</td>
<td>2</td><td>1</td><td>4</td><td>1</td><td>0</td></tr>
<tr><th>2024-08-24</th><td>75</td><td>0.10</td><td>0.00</td><td>2</td><td>1</td>
<td>3</td><td>0</td><td>2</td><td>0</td><td>1</td></tr>
</tbody></table>--></body></html>
"""

SAMPLE_API_PLAYER = {
    "player": {
        "id": 123,
        "name": "Jane Doe",
        "nationality": "England",
        "position": "FW",
        "birth": {"date": "1999-05-01"},
        "gender": "female",
    }
}

MATCH_KEYS = (
    "player_id", "match_date", "minutes_played", "xg", "xa",
    "progressive_passes", "progressive_carries", "tackles", "blocks",
    "interceptions", "dribbled_past", "errors_leading_to_shot",
)


class _Result:
    def execute(self) -> dict:
        return {"ok": True}


class _Table:
    def __init__(self) -> None:
        self.inserted: list[dict] = []
        self.upserted: list[dict] = []

    def insert(self, rows: list[dict], **kwargs: object) -> _Result:
        self.inserted.extend(rows)
        return _Result()

    def upsert(self, rows: list[dict], **kwargs: object) -> _Result:
        self.upserted.extend(rows)
        return _Result()


class _FakeDB:
    def __init__(self) -> None:
        self.tables = {n: _Table() for n in (
            "players", "match_logs", "injuries", "contracts"
        )}

    def table(self, name: str) -> _Table:
        return self.tables[name]


@pytest.mark.asyncio
async def test_async_rate_limiter_enforces_interval() -> None:
    limiter = AsyncRateLimiter(min_interval_sec=0.05)
    t0 = time.perf_counter()
    await limiter.acquire()
    await limiter.acquire()
    assert time.perf_counter() - t0 >= 0.05


@pytest.mark.asyncio
async def test_daily_quota_exhaustion() -> None:
    quota = DailyQuotaLimiter(daily_limit=2)
    await quota.acquire()
    await quota.acquire()
    assert quota.remaining == 0
    with pytest.raises(RuntimeError, match="Daily quota exhausted"):
        await quota.acquire()


def test_ttl_cache_and_constants() -> None:
    cache: TTLCache[str] = TTLCache(default_ttl=timedelta(days=7))
    cache.set("k", "v")
    assert cache.get("k") == "v"
    cache._store["k"].expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert cache.get("k") is None
    assert SEASONAL_STATS_TTL == timedelta(days=7)
    assert INJURY_TTL == timedelta(hours=24)
    assert is_fresh(datetime.now(timezone.utc), timedelta(hours=1))
    assert not is_fresh(
        datetime.now(timezone.utc) - timedelta(days=2), timedelta(hours=24)
    )


def test_fbref_metric_map_and_parse() -> None:
    assert FBREF_METRIC_MAP["PrgP"] == "progressive_passes"
    assert FBREF_METRIC_MAP["Err"] == "errors_leading_to_shot"
    mapped = map_fbref_keys({"PrgP": 7, "Err": 1, "xG": 0.5})
    assert mapped == {
        "progressive_passes": 7,
        "errors_leading_to_shot": 1,
        "xg": 0.5,
    }

    rows = parse_fbref_match_log_table(SAMPLE_FBREF_HTML)
    assert len(rows) == 2
    player_id = uuid4()
    match = transform_fbref_match_row(rows[0], player_id)
    assert match.match_date == date(2024, 8, 17)
    assert match.minutes_played == 90
    assert match.xg == pytest.approx(0.40)
    assert match.progressive_passes == 5
    assert match.errors_leading_to_shot == 0
    payload = match.model_dump(mode="json")
    for key in MATCH_KEYS:
        assert key in payload


def test_transform_apifootball_payloads() -> None:
    player = transform_apifootball_player(SAMPLE_API_PLAYER)
    assert player.name == "Jane Doe"
    assert player.gender == "female"
    assert player.birth_date == date(1999, 5, 1)

    pid = uuid4()
    injury = transform_apifootball_injury(
        {
            "date": "2025-01-10",
            "player": {
                "reason": "Hamstring",
                "duration_days": 21,
                "is_recurring": True,
                "recurrence_type": "muscle",
            },
        },
        pid,
    )
    assert injury.body_part == "Hamstring" and injury.is_recurring is True

    contract = transform_apifootball_contract(
        {"contract_until": "2027-06-30"}, pid, as_of=date(2026, 6, 30)
    )
    assert contract.remaining_months == 12


@pytest.mark.asyncio
async def test_fbref_scraper_uses_cache() -> None:
    calls = {"n": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, text=SAMPLE_FBREF_HTML)

    scraper = FBrefScraper(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        rate_limiter=AsyncRateLimiter(min_interval_sec=0),
    )
    first = await scraper.get_player_match_logs("/en/players/abc/matchlogs")
    second = await scraper.get_player_match_logs("/en/players/abc/matchlogs")
    assert first == second and calls["n"] == 1
    await scraper.aclose()


@pytest.mark.asyncio
async def test_apifootball_injury_cache_and_quota() -> None:
    calls = {"n": 0}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(
            200, json={"response": [{"date": "2025-01-01", "player": {"reason": "Knee"}}]}
        )

    api = APIFootballClient(
        api_key="test",
        client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="https://v3.football.api-sports.io",
        ),
        daily_quota=DailyQuotaLimiter(daily_limit=5),
        pace_limiter=AsyncRateLimiter(min_interval_sec=0),
    )
    a = await api.get_injuries(player=1, cache_key="inj:1")
    b = await api.get_injuries(player=1, cache_key="inj:1")
    assert a == b and calls["n"] == 1 and api.quota_remaining == 4
    await api.aclose()


@pytest.mark.asyncio
async def test_sync_service_writes_schema_payloads() -> None:
    player_id = uuid4()
    fbref = MagicMock()
    fbref.get_player_match_logs = AsyncMock(
        return_value=[{
            "Date": "2024-08-17", "Min": "90", "xG": "0.4", "xA": "0.2",
            "PrgP": "5", "PrgC": "3", "Tkl": "2", "Blocks": "1",
            "Int": "4", "Lost": "1", "Err": "0",
        }]
    )
    fbref.aclose = AsyncMock()
    api = MagicMock()
    api.get_player_profile = AsyncMock(return_value=SAMPLE_API_PLAYER)
    api.get_injuries = AsyncMock(
        return_value=[{"date": "2025-01-10", "player": {"reason": "Ankle", "duration_days": 7}}]
    )
    api.aclose = AsyncMock()

    db = _FakeDB()
    service = IngestionSyncService(supabase=db, fbref=fbref, apifootball=api)
    result = await service.sync_player_bundle(
        api_player_id=123,
        fbref_path="/en/players/abc/matchlogs",
        player_uuid=player_id,
        contract_raw={"contract_until": "2028-06-30"},
        injury_params={"player": 123},
    )
    assert result["player"].name == "Jane Doe"
    assert db.tables["players"].upserted[0]["name"] == "Jane Doe"
    assert "external_apifootball_id" not in db.tables["players"].upserted[0]
    assert db.tables["match_logs"].inserted[0]["progressive_passes"] == 5
    assert db.tables["injuries"].inserted[0]["body_part"] == "Ankle"
    assert db.tables["contracts"].upserted[0]["expiration_date"] == "2028-06-30"
    await service.aclose()
