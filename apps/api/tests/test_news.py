"""Unit tests for News Hub RSS, entities, credibility, and clustering."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.news.cluster import NewsItem, cluster_news_items, dedupe_clusters
from app.news.credibility import (
    SCORE_OFFICIAL,
    SCORE_RUMOR,
    SCORE_TIER1,
    SCORE_TIER2,
    credibility_label,
    credibility_score,
)
from app.news.entity_extractor import PlayerEntityExtractor, PlayerRef
from app.news.rss_fetcher import RSSFetcher, parse_feed_xml
from app.news.service import NewsHubService, curate_articles

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Football</title>
  <item>
    <title>Marcus Hale edges closer to Valencia move</title>
    <link>https://www.bbc.co.uk/sport/football/articles/1</link>
    <description>Forward Marcus Hale is in talks with Valencia CF.</description>
    <pubDate>Mon, 15 Jul 2024 10:00:00 GMT</pubDate>
  </item>
  <item>
    <title>Hale transfer latest</title>
    <link>https://www.goal.com/en/news/hale</link>
    <description>Sources say Marcus Hale could leave this summer.</description>
    <pubDate>Mon, 15 Jul 2024 12:00:00 GMT</pubDate>
  </item>
</channel></rss>
"""


def test_credibility_scores_by_domain() -> None:
    assert credibility_score("https://www.arsenal.com/news") == SCORE_OFFICIAL
    assert credibility_score("https://www.bbc.co.uk/sport") == SCORE_TIER1
    assert credibility_score("https://www.skysports.com/football") == SCORE_TIER1
    assert credibility_score("https://theathletic.com/x") == SCORE_TIER1
    assert credibility_score("https://www.goal.com/en") == SCORE_TIER2
    assert credibility_score("https://www.transfermarkt.com/x") == SCORE_TIER2
    assert credibility_score("https://twitter.com/user/status/1") == SCORE_RUMOR
    assert credibility_score("https://www.thesun.co.uk/sport") == SCORE_RUMOR
    assert credibility_label(SCORE_TIER1) == "tier1"


def test_parse_rss_xml() -> None:
    articles = parse_feed_xml(SAMPLE_RSS, feed_url="https://feeds.bbci.co.uk/sport/rss.xml")
    assert len(articles) == 2
    assert "Marcus Hale" in articles[0].title
    assert articles[0].source_domain.endswith("bbc.co.uk")


def test_entity_fuzzy_and_exact_match() -> None:
    pid = uuid4()
    extractor = PlayerEntityExtractor(
        [PlayerRef(id=pid, name="Marcus Hale"), PlayerRef(id=uuid4(), name="Elena Brooks")]
    )
    hits = extractor.match_text("Reports link Marcus Hale with a La Liga switch")
    assert hits and hits[0].player.name == "Marcus Hale"
    assert extractor.primary_player("No names here") is None
    # Fuzzy near-match
    soft = extractor.match_text("Marucs Hale eyes move")  # typo
    assert soft  # SequenceMatcher should still clear threshold on close names


def test_six_hour_clustering() -> None:
    pid = uuid4()
    t0 = datetime(2024, 7, 15, 10, 0, tzinfo=timezone.utc)

    def item(hours: float, cred: float, title: str) -> NewsItem:
        return NewsItem(
            title=title,
            summary="",
            link=f"https://example.com/{hours}",
            published_at=t0 + timedelta(hours=hours),
            source_domain="bbc.co.uk",
            credibility=cred,
            credibility_label="tier1",
            player_id=pid,
            player_name="Marcus Hale",
        )

    # Within 6h → one cluster; +7h → new cluster
    items = [
        item(0, 0.70, "low"),
        item(3, 0.85, "high"),
        item(7, 0.85, "later"),
    ]
    clusters = cluster_news_items(items)
    assert len(clusters) == 2
    first = next(c for c in clusters if len(c.items) == 2)
    assert first.representative.title == "high"  # higher credibility
    reps = dedupe_clusters(clusters)
    assert len(reps) == 2


def test_curate_pipeline_dedupes_same_player() -> None:
    articles = parse_feed_xml(SAMPLE_RSS)
    players = [PlayerRef(id=uuid4(), name="Marcus Hale")]
    curated, n_clusters = curate_articles(articles, players)
    assert n_clusters == 1
    assert len(curated) == 1
    assert curated[0].player_name == "Marcus Hale"
    assert curated[0].cluster_size == 2
    # BBC (0.85) beats Goal (0.70)
    assert curated[0].credibility == SCORE_TIER1


def test_rss_fetcher_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=SAMPLE_RSS)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = RSSFetcher(feeds=["https://example.com/rss"], client=client)
    rows = fetcher.fetch_all()
    assert len(rows) == 2
    fetcher.close()


def test_news_endpoint_with_injected_service(monkeypatch: pytest.MonkeyPatch) -> None:
    sample = parse_feed_xml(SAMPLE_RSS)
    players = [PlayerRef(id=uuid4(), name="Marcus Hale")]

    class FakeService(NewsHubService):
        def get_curated_news(self):  # type: ignore[override]
            items, clusters = curate_articles(sample, players)
            from app.news.service import NewsListResponse

            return NewsListResponse(items=items, fetched=len(sample), clusters=clusters)

    monkeypatch.setattr("app.routes.news.NewsHubService", FakeService)
    client = TestClient(app)
    res = client.get("/v1/news")
    assert res.status_code == 200
    body = res.json()
    assert body["fetched"] == 2
    assert body["clusters"] == 1
    assert len(body["items"]) == 1


def test_health_includes_uptime() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "uptime_seconds" in body
    assert "uptime_human" in body
    assert body["uptime_seconds"] >= 0
