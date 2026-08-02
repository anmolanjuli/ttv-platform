"""News Hub API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.news.service import NewsHubService, NewsListResponse

router = APIRouter(prefix="/v1/news", tags=["news"])


@router.get("", response_model=NewsListResponse)
def list_news(
    limit: int = Query(default=50, ge=1, le=100),
) -> NewsListResponse:
    """Return curated, deduplicated football news items."""
    try:
        result = NewsHubService().get_curated_news()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return NewsListResponse(
        items=result.items[:limit],
        fetched=result.fetched,
        clusters=result.clusters,
    )
