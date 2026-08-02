"""Orchestrate FBref + API-Football ingestion into Supabase tables."""

from __future__ import annotations

import os
from typing import Any, Protocol
from uuid import UUID

from app.ingestion.apifootball_client import APIFootballClient
from app.ingestion.fbref_scraper import FBrefScraper
from app.ingestion.transformer import (
    ContractRow,
    InjuryRow,
    MatchLogRow,
    PlayerRow,
    transform_apifootball_contract,
    transform_apifootball_injury,
    transform_apifootball_player,
    transform_fbref_match_row,
)


class SupabaseTable(Protocol):
    def upsert(self, rows: list[dict[str, Any]], **kwargs: Any) -> Any: ...
    def insert(self, rows: list[dict[str, Any]], **kwargs: Any) -> Any: ...


class SupabaseClientLike(Protocol):
    def table(self, name: str) -> SupabaseTable: ...


def create_supabase_client(
    url: str | None = None, key: str | None = None
) -> Any:
    """Lazy-create the official supabase-py client from env or args."""
    from supabase import create_client

    supabase_url = url or os.getenv("SUPABASE_URL", "")
    supabase_key = key or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv(
        "SUPABASE_KEY", ""
    )
    if not supabase_url or not supabase_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY/KEY required")
    return create_client(supabase_url, supabase_key)


class IngestionSyncService:
    """Pull external sources, transform to schema rows, write to Supabase."""

    def __init__(
        self,
        supabase: SupabaseClientLike,
        fbref: FBrefScraper | None = None,
        apifootball: APIFootballClient | None = None,
    ) -> None:
        self.db = supabase
        self.fbref = fbref or FBrefScraper()
        self.api = apifootball or APIFootballClient()

    async def aclose(self) -> None:
        await self.fbref.aclose()
        await self.api.aclose()

    async def sync_player_from_apifootball(self, api_player_id: int) -> PlayerRow:
        profile = await self.api.get_player_profile(api_player_id)
        if not profile:
            raise ValueError(f"No API-Football player for id={api_player_id}")
        row = transform_apifootball_player(profile)
        payload = row.model_dump(mode="json", exclude_none=True)
        # Strip ingestion-only external ids not present in DB schema
        payload.pop("external_fbref_id", None)
        payload.pop("external_apifootball_id", None)
        self.db.table("players").upsert([payload]).execute()
        return row

    async def sync_fbref_match_logs(
        self, player_path: str, player_id: UUID
    ) -> list[MatchLogRow]:
        raw_rows = await self.fbref.get_player_match_logs(player_path)
        match_rows = [
            transform_fbref_match_row(raw, player_id) for raw in raw_rows
        ]
        if match_rows:
            payloads = [r.model_dump(mode="json") for r in match_rows]
            self.db.table("match_logs").insert(payloads).execute()
        return match_rows

    async def sync_injuries(
        self, player_id: UUID, **injury_params: Any
    ) -> list[InjuryRow]:
        raw_rows = await self.api.get_injuries(**injury_params)
        injuries = [
            transform_apifootball_injury(raw, player_id) for raw in raw_rows
        ]
        if injuries:
            payloads = [r.model_dump(mode="json") for r in injuries]
            self.db.table("injuries").insert(payloads).execute()
        return injuries

    async def sync_contract(
        self, player_id: UUID, contract_raw: dict[str, Any]
    ) -> ContractRow:
        row = transform_apifootball_contract(contract_raw, player_id)
        self.db.table("contracts").upsert(
            [row.model_dump(mode="json")]
        ).execute()
        return row

    async def sync_player_bundle(
        self,
        *,
        api_player_id: int,
        fbref_path: str,
        player_uuid: UUID,
        contract_raw: dict[str, Any] | None = None,
        injury_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Full refresh path: profile → match logs → injuries → contract."""
        player = await self.sync_player_from_apifootball(api_player_id)
        matches = await self.sync_fbref_match_logs(fbref_path, player_uuid)
        injuries = await self.sync_injuries(player_uuid, **(injury_params or {}))
        contract = None
        if contract_raw:
            contract = await self.sync_contract(player_uuid, contract_raw)
        return {
            "player": player,
            "match_logs": matches,
            "injuries": injuries,
            "contract": contract,
        }
