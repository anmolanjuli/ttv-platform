"""Duplicate rumor clustering within a 6-hour window (§5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Sequence
from uuid import UUID

CLUSTER_WINDOW = timedelta(hours=6)


@dataclass
class NewsItem:
    title: str
    summary: str
    link: str
    published_at: datetime
    source_domain: str
    credibility: float
    credibility_label: str
    player_id: UUID | None = None
    player_name: str | None = None


@dataclass
class NewsCluster:
    player_id: UUID | None
    player_name: str | None
    window_start: datetime
    items: list[NewsItem] = field(default_factory=list)

    @property
    def representative(self) -> NewsItem:
        """Highest-credibility article; ties → most recent."""
        return max(
            self.items,
            key=lambda i: (i.credibility, i.published_at),
        )

    @property
    def max_credibility(self) -> float:
        return max(i.credibility for i in self.items)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def cluster_news_items(
    items: Sequence[NewsItem],
    *,
    window: timedelta = CLUSTER_WINDOW,
) -> list[NewsCluster]:
    """Group items that share a player and fall within `window` (default 6h).

    Articles without a matched player each form a singleton cluster.
    """
    # Sort ascending so we grow windows forward in time
    ordered = sorted(items, key=lambda i: _ensure_utc(i.published_at))
    clusters: list[NewsCluster] = []

    for item in ordered:
        published = _ensure_utc(item.published_at)
        placed = False
        if item.player_id is not None or item.player_name:
            for cluster in clusters:
                same_player = (
                    item.player_id is not None
                    and cluster.player_id == item.player_id
                ) or (
                    item.player_id is None
                    and item.player_name
                    and cluster.player_name
                    and item.player_name.lower() == cluster.player_name.lower()
                )
                if not same_player:
                    continue
                # Compare against cluster window start (first article time)
                if abs(published - cluster.window_start) <= window:
                    # Also allow chaining: within window of any member
                    latest = max(_ensure_utc(i.published_at) for i in cluster.items)
                    earliest = min(_ensure_utc(i.published_at) for i in cluster.items)
                    if published - earliest <= window or abs(published - latest) <= window:
                        cluster.items.append(item)
                        placed = True
                        break
        if not placed:
            clusters.append(
                NewsCluster(
                    player_id=item.player_id,
                    player_name=item.player_name,
                    window_start=published,
                    items=[item],
                )
            )
    return clusters


def dedupe_clusters(clusters: Sequence[NewsCluster]) -> list[NewsItem]:
    """Collapse each cluster to its representative article."""
    return [c.representative for c in clusters]
