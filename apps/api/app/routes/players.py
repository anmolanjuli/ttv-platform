"""Player profile and valuation routes backed by Supabase."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.schemas.players import (
    CalculatePlayerRequest,
    CalculatePlayerResponse,
    PlayerDetailResponse,
)
from app.services.valuation_service import PlayerValuationService

router = APIRouter(prefix="/v1/players", tags=["players"])


@router.get("/{player_id}", response_model=PlayerDetailResponse)
def get_player(player_id: UUID) -> PlayerDetailResponse:
    """Fetch player profile, match logs, contract, injuries, latest TTV."""
    try:
        return PlayerValuationService().get_player_detail(player_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/{player_id}/calculate", response_model=CalculatePlayerResponse)
def calculate_player(
    player_id: UUID, body: CalculatePlayerRequest
) -> CalculatePlayerResponse:
    """Run TTV engine from Supabase data and persist into calculated_ttv."""
    try:
        return PlayerValuationService().calculate_and_persist(player_id, body)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
