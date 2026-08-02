"""RSS feed fetcher for football news outlets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Sequence

import feedparser
import httpx

DEFAULT_FEEDS: tuple[str, ...] = (
    "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "https://www.skysports.com/rss/12040",
    "https://www.goal.com/feeds/en/news",
)


@dataclass(frozen=True)
class RawArticle:
    title: str
    summary: str
    link: str
    published_at: datetime
    source_domain: str
    feed_url: str


def configured_feed_urls() -> list[str]:
    raw = os.getenv("NEWS_RSS_FEEDS", "").strip()
    if not raw:
        return list(DEFAULT_FEEDS)
    return [u.strip() for u in raw.split(",") if u.strip()]


def _parse_published(entry: dict[str, Any]) -> datetime:
    for key in ("published", "updated", "created"):
        value = entry.get(key)
        if not value:
            continue
        try:
            dt = parsedate_to_datetime(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except (TypeError, ValueError, IndexError):
            continue
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def parse_feed_xml(xml_text: str, feed_url: str = "") -> list[RawArticle]:
    """Parse RSS/Atom XML into RawArticle rows (no network)."""
    parsed = feedparser.parse(xml_text)
    feed_link = feed_url or getattr(parsed, "href", "") or ""
    source = ""
    if feed_link:
        from app.news.credibility import normalize_domain

        source = normalize_domain(feed_link)

    articles: list[RawArticle] = []
    for entry in parsed.entries:
        link = str(entry.get("link") or "")
        title = str(entry.get("title") or "").strip()
        summary = str(entry.get("summary") or entry.get("description") or "").strip()
        if not title:
            continue
        from app.news.credibility import normalize_domain

        domain = normalize_domain(link) if link else source
        articles.append(
            RawArticle(
                title=title,
                summary=summary,
                link=link,
                published_at=_parse_published(entry),
                source_domain=domain or source or "unknown",
                feed_url=feed_url,
            )
        )
    return articles


class RSSFetcher:
    """HTTPX-backed RSS client with injectable client for tests."""

    def __init__(
        self,
        feeds: Sequence[str] | None = None,
        client: httpx.Client | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.feeds = list(feeds) if feeds is not None else configured_feed_urls()
        self._owns = client is None
        self._client = client or httpx.Client(timeout=timeout, follow_redirects=True)

    def close(self) -> None:
        if self._owns:
            self._client.close()

    def fetch_all(self) -> list[RawArticle]:
        items: list[RawArticle] = []
        for url in self.feeds:
            try:
                response = self._client.get(url)
                response.raise_for_status()
                items.extend(parse_feed_xml(response.text, feed_url=url))
            except Exception:
                # Skip dead feeds on free tier; keep remaining outlets.
                continue
        return items
