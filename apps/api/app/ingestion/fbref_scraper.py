"""FBref HTML scraper for per-90 / match-log metrics (1 req/sec)."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.ingestion.rate_limiter import (
    SEASONAL_STATS_TTL,
    AsyncRateLimiter,
    TTLCache,
)

FBREF_BASE = "https://fbref.com"


class FBrefScraper:
    """Fetch and parse FBref player match logs / seasonal summary tables."""

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        rate_limiter: AsyncRateLimiter | None = None,
        cache: TTLCache[list[dict[str, Any]]] | None = None,
    ) -> None:
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": "TTV-Ingestion/0.1 (research; rate-limited)"},
            follow_redirects=True,
        )
        self._limiter = rate_limiter or AsyncRateLimiter(min_interval_sec=1.0)
        self._cache = cache or TTLCache(default_ttl=SEASONAL_STATS_TTL)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def fetch_html(self, path_or_url: str) -> str:
        """GET a FBref page with strict 1 req/sec pacing."""
        await self._limiter.acquire()
        url = path_or_url if path_or_url.startswith("http") else urljoin(FBREF_BASE, path_or_url)
        response = await self._client.get(url)
        response.raise_for_status()
        return response.text

    async def get_player_match_logs(
        self, player_path: str, *, use_cache: bool = True
    ) -> list[dict[str, Any]]:
        """Return parsed match-log rows for a player path (7-day TTL cache)."""
        cache_key = f"fbref:match_logs:{player_path}"
        if use_cache:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached
        html = await self.fetch_html(player_path)
        rows = parse_fbref_match_log_table(html)
        self._cache.set(cache_key, rows, ttl=SEASONAL_STATS_TTL)
        return rows


def parse_fbref_match_log_table(html: str) -> list[dict[str, Any]]:
    """Parse the first match-logs style table from FBref HTML into dict rows.

    Expected headers include Date, Min, xG, xA, PrgP, PrgC, Tkl, Blocks, Int, Err.
    FBref often comments-out tables; we unwrap HTML comments before parsing.
    """
    cleaned = _unwrap_html_comments(html)
    soup = BeautifulSoup(cleaned, "html.parser")
    table = _find_stats_table(soup)
    if table is None:
        return []

    headers = [
        th.get_text(strip=True)
        for th in table.select("thead tr:last-child th")
    ]
    if not headers:
        headers = [th.get_text(strip=True) for th in table.select("tr th")]

    rows: list[dict[str, Any]] = []
    for tr in table.select("tbody tr"):
        if tr.get("class") and "spacer" in " ".join(tr.get("class", [])):
            continue
        cells = tr.find_all(["th", "td"])
        if not cells:
            continue
        values = [c.get_text(strip=True) for c in cells]
        # Align to header length
        if len(values) < len(headers):
            values.extend([""] * (len(headers) - len(values)))
        record = {headers[i]: values[i] for i in range(len(headers))}
        if not record.get("Date") or record.get("Date") == "Date":
            continue
        rows.append(record)
    return rows


def _unwrap_html_comments(html: str) -> str:
    """FBref hides some tables inside HTML comments — surface them for BS4."""
    return re.sub(r"<!--|-->", "", html)


def _find_stats_table(soup: BeautifulSoup) -> Any:
    for table in soup.find_all("table"):
        header_text = " ".join(th.get_text(strip=True) for th in table.find_all("th"))
        if "xG" in header_text or "PrgP" in header_text or "Min" in header_text:
            return table
    return soup.find("table")
