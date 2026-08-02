"""FastAPI entrypoint for the TTV valuation engine."""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.engine.calculator import calculate_sporting_ttv
from app.routes.news import router as news_router
from app.routes.players import router as players_router
from app.schemas.valuation import ValuationRequest, ValuationResponse

_STARTED_MONOTONIC = time.monotonic()
_STARTED_AT = datetime.now(timezone.utc)

app = FastAPI(
    title="TTV Valuation API",
    description="True Transfer Value v3.0 sporting valuation engine (Phase 1 MVP)",
    version=__version__,
)

_default_origins = "http://localhost:3000,http://127.0.0.1:3000"
_cors = [o.strip() for o in os.getenv("CORS_ORIGINS", _default_origins).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(players_router)
app.include_router(news_router)


@app.get("/health")
def health() -> dict[str, object]:
    """Liveness probe with uptime stats (keeps Render free tier warm)."""
    uptime_sec = round(time.monotonic() - _STARTED_MONOTONIC, 3)
    return {
        "status": "ok",
        "version": __version__,
        "started_at": _STARTED_AT.isoformat(),
        "uptime_seconds": uptime_sec,
        "uptime_human": _format_uptime(uptime_sec),
    }


def _format_uptime(seconds: float) -> str:
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}h {minutes}m {secs}s"


@app.post("/v1/valuate", response_model=ValuationResponse)
def valuate(payload: ValuationRequest) -> ValuationResponse:
    """Run the full sporting TTV pipeline (§§2.1–2.8)."""
    try:
        return calculate_sporting_ttv(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
