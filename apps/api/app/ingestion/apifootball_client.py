"""API-Football async client with daily quota and 15-minute polling."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

import httpx

from app.ingestion.rate_limiter import (
    APIFOOTBALL_DAILY_LIMIT,
    INJURY_TTL,
    AsyncRateLimiter,
    DailyQuotaLimiter,
    TTLCache,
)

APIFOOTBALL_BASE = "https://v3.football.api-sports.io"
DEFAULT_POLL_INTERVAL_SEC = 15 * 60  # 15-minute polling strategy (§6)


class APIFootballClient:
    """Thin HTTPX wrapper for fixtures, players, injuries, and contracts."""

    def __init__(
        self,
        api_key: str | None = None,
        client: httpx.AsyncClient | None = None,
        daily_quota: DailyQuotaLimiter | None = None,
        pace_limiter: AsyncRateLimiter | None = None,
        injury_cache: TTLCache[list[dict[str, Any]]] | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("APIFOOTBALL_API_KEY", "")
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=APIFOOTBALL_BASE,
            timeout=30.0,
            headers={
                "x-apisports-key": self.api_key,
                "Accept": "application/json",
            },
        )
        self._quota = daily_quota or DailyQuotaLimiter(APIFOOTBALL_DAILY_LIMIT)
        # Soft pacing between calls within the daily budget
        self._pace = pace_limiter or AsyncRateLimiter(min_interval_sec=0.5)
        self._injury_cache = injury_cache or TTLCache(default_ttl=INJURY_TTL)
        self._poll_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def aclose(self) -> None:
        await self.stop_polling()
        if self._owns_client:
            await self._client.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        await self._quota.acquire()
        await self._pace.acquire()
        response = await self._client.get(path, params=params or {})
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and payload.get("errors"):
            raise RuntimeError(f"API-Football error: {payload['errors']}")
        return payload if isinstance(payload, dict) else {"response": payload}

    async def get_fixtures(self, **params: Any) -> list[dict[str, Any]]:
        """Fetch live/upcoming fixtures (counts against daily quota)."""
        data = await self._get("/fixtures", params=params)
        return list(data.get("response") or [])

    async def get_players(self, **params: Any) -> list[dict[str, Any]]:
        data = await self._get("/players", params=params)
        return list(data.get("response") or [])

    async def get_injuries(
        self, *, cache_key: str | None = None, use_cache: bool = True, **params: Any
    ) -> list[dict[str, Any]]:
        """Injuries endpoint with 24-hour TTL cache before re-fetch."""
        key = cache_key or f"injuries:{sorted(params.items())}"
        if use_cache:
            cached = self._injury_cache.get(key)
            if cached is not None:
                return cached
        data = await self._get("/injuries", params=params)
        rows = list(data.get("response") or [])
        self._injury_cache.set(key, rows, ttl=INJURY_TTL)
        return rows

    async def get_player_profile(self, player_id: int) -> dict[str, Any] | None:
        """Player profile including team / contract metadata when present."""
        rows = await self.get_players(id=player_id)
        return rows[0] if rows else None

    async def start_polling(
        self,
        handler: Callable[[list[dict[str, Any]]], Awaitable[None]],
        *,
        interval_sec: float = DEFAULT_POLL_INTERVAL_SEC,
        fixture_params: dict[str, Any] | None = None,
    ) -> None:
        """Poll fixtures every `interval_sec` (default 15 minutes) until stopped."""
        if self._poll_task and not self._poll_task.done():
            raise RuntimeError("Polling already running")
        self._stop_event.clear()
        params = fixture_params or {"live": "all"}

        async def _loop() -> None:
            while not self._stop_event.is_set():
                try:
                    fixtures = await self.get_fixtures(**params)
                    await handler(fixtures)
                except Exception:
                    # Swallow per-tick errors so the poll loop stays alive;
                    # callers should log via their own wrapper if needed.
                    pass
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(), timeout=interval_sec
                    )
                except TimeoutError:
                    continue

        self._poll_task = asyncio.create_task(_loop())

    async def stop_polling(self) -> None:
        self._stop_event.set()
        if self._poll_task is not None:
            await self._poll_task
            self._poll_task = None

    @property
    def quota_remaining(self) -> int:
        return self._quota.remaining

    @staticmethod
    def utc_now() -> datetime:
        return datetime.now(timezone.utc)
