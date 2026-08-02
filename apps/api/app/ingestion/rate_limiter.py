"""Async rate limiting and TTL cache helpers for free-tier ingestion.

Constraints (TTV v3.0 §6):
  - FBref: max 1 request / second
  - API-Football: max 100 requests / day
  - Seasonal stats cache TTL: 7 days
  - Injury records cache TTL: 24 hours
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Hashable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Generic, TypeVar

T = TypeVar("T")

FBREF_MIN_INTERVAL_SEC = 1.0
APIFOOTBALL_DAILY_LIMIT = 100
SEASONAL_STATS_TTL = timedelta(days=7)
INJURY_TTL = timedelta(hours=24)


class AsyncRateLimiter:
    """Enforce a minimum interval between async acquisitions (e.g. 1 req/sec)."""

    def __init__(self, min_interval_sec: float = FBREF_MIN_INTERVAL_SEC) -> None:
        if min_interval_sec < 0:
            raise ValueError("min_interval_sec must be >= 0")
        self.min_interval_sec = min_interval_sec
        self._lock = asyncio.Lock()
        self._last_acquired_at: float | None = None

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            if self._last_acquired_at is not None:
                wait = self.min_interval_sec - (now - self._last_acquired_at)
                if wait > 0:
                    await asyncio.sleep(wait)
            self._last_acquired_at = time.monotonic()


class DailyQuotaLimiter:
    """Cap total acquisitions per UTC calendar day (e.g. 100 req/day)."""

    def __init__(self, daily_limit: int = APIFOOTBALL_DAILY_LIMIT) -> None:
        if daily_limit < 1:
            raise ValueError("daily_limit must be >= 1")
        self.daily_limit = daily_limit
        self._lock = asyncio.Lock()
        self._day_key: str | None = None
        self._count = 0

    @staticmethod
    def _utc_day_key(now: datetime | None = None) -> str:
        ts = now or datetime.now(timezone.utc)
        return ts.astimezone(timezone.utc).strftime("%Y-%m-%d")

    @property
    def remaining(self) -> int:
        return max(0, self.daily_limit - self._count)

    async def acquire(self) -> None:
        async with self._lock:
            day = self._utc_day_key()
            if self._day_key != day:
                self._day_key = day
                self._count = 0
            if self._count >= self.daily_limit:
                raise RuntimeError(
                    f"Daily quota exhausted ({self.daily_limit} requests/day)"
                )
            self._count += 1


@dataclass
class CacheEntry(Generic[T]):
    value: T
    expires_at: datetime


@dataclass
class TTLCache(Generic[T]):
    """In-memory TTL cache for seasonal stats (7d) and injuries (24h)."""

    default_ttl: timedelta
    _store: dict[Hashable, CacheEntry[T]] = field(default_factory=dict)

    def get(self, key: Hashable) -> T | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        if datetime.now(timezone.utc) >= entry.expires_at:
            del self._store[key]
            return None
        return entry.value

    def set(self, key: Hashable, value: T, ttl: timedelta | None = None) -> None:
        lifetime = ttl if ttl is not None else self.default_ttl
        self._store[key] = CacheEntry(
            value=value,
            expires_at=datetime.now(timezone.utc) + lifetime,
        )

    def clear(self) -> None:
        self._store.clear()


def is_fresh(fetched_at: datetime, ttl: timedelta) -> bool:
    """Return True if fetched_at is still within ttl of now (UTC)."""
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) < fetched_at + ttl
