"""News Hub orchestration: fetch → score → match → cluster."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Sequence
from uuid import UUID

from pydantic import BaseModel, Field

from app.news.cluster import NewsItem, cluster_news_items
from app.news.credibility import credibility_label, credibility_score
from app.news.entity_extractor import PlayerEntityExtractor, PlayerRef
from app.news.rss_fetcher import RSSFetcher, RawArticle


class CuratedNewsOut(BaseModel):
    title: str
    summary: str
    link: str
    published_at: datetime
    source_domain: str
    credibility: float
    credibility_label: str
    player_id: UUID | None = None
    player_name: str | None = None
    cluster_size: int = 1


class NewsListResponse(BaseModel):
    items: list[CuratedNewsOut] = Field(default_factory=list)
    fetched: int = 0
    clusters: int = 0


def articles_to_scored(
    articles: Sequence[RawArticle],
    extractor: PlayerEntityExtractor,
) -> list[NewsItem]:
    items: list[NewsItem] = []
    for art in articles:
        blob = f"{art.title} {art.summary}"
        hit = extractor.primary_player(blob)
        score = credibility_score(art.source_domain or art.link)
        items.append(
            NewsItem(
                title=art.title,
                summary=art.summary,
                link=art.link,
                published_at=art.published_at,
                source_domain=art.source_domain,
                credibility=score,
                credibility_label=credibility_label(score),
                player_id=hit.id if hit else None,
                player_name=hit.name if hit else None,
            )
        )
    return items


def curate_articles(
    articles: Sequence[RawArticle],
    players: Sequence[PlayerRef],
) -> tuple[list[CuratedNewsOut], int]:
    extractor = PlayerEntityExtractor(players)
    scored = articles_to_scored(articles, extractor)
    clusters = cluster_news_items(scored)
    # Attach cluster sizes onto representatives
    out: list[CuratedNewsOut] = []
    for cluster in clusters:
        rep = cluster.representative
        out.append(
            CuratedNewsOut(
                title=rep.title,
                summary=rep.summary,
                link=rep.link,
                published_at=rep.published_at,
                source_domain=rep.source_domain,
                credibility=rep.credibility,
                credibility_label=rep.credibility_label,
                player_id=rep.player_id,
                player_name=rep.player_name,
                cluster_size=len(cluster.items),
            )
        )
    out.sort(key=lambda i: (i.credibility, i.published_at), reverse=True)
    return out, len(clusters)


def load_players_from_supabase(client: Any) -> list[PlayerRef]:
    res = client.table("players").select("id,name").execute()
    rows = res.data or []
    refs: list[PlayerRef] = []
    for row in rows:
        refs.append(
            PlayerRef(
                id=UUID(str(row["id"])) if row.get("id") else None,
                name=str(row["name"]),
            )
        )
    return refs


class NewsHubService:
    def __init__(
        self,
        fetcher: RSSFetcher | None = None,
        players: Sequence[PlayerRef] | None = None,
        supabase: Any | None = None,
    ) -> None:
        self.fetcher = fetcher or RSSFetcher()
        self._players = list(players) if players is not None else None
        self._supabase = supabase

    def resolve_players(self) -> list[PlayerRef]:
        if self._players is not None:
            return self._players
        if self._supabase is not None:
            return load_players_from_supabase(self._supabase)
        try:
            from app.services.player_repository import get_supabase

            return load_players_from_supabase(get_supabase())
        except Exception:
            return []

    def get_curated_news(self) -> NewsListResponse:
        articles = self.fetcher.fetch_all()
        players = self.resolve_players()
        items, n_clusters = curate_articles(articles, players)
        return NewsListResponse(
            items=items, fetched=len(articles), clusters=n_clusters
        )
