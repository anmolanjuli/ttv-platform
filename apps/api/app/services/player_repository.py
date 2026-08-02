"""Supabase repository for players, match logs, contracts, injuries, TTV."""

from __future__ import annotations

import os
from typing import Any, Protocol
from uuid import UUID


class QueryResult(Protocol):
    data: Any


class TableQuery(Protocol):
    def select(self, *args: Any, **kwargs: Any) -> TableQuery: ...
    def eq(self, *args: Any, **kwargs: Any) -> TableQuery: ...
    def order(self, *args: Any, **kwargs: Any) -> TableQuery: ...
    def limit(self, *args: Any, **kwargs: Any) -> TableQuery: ...
    def insert(self, *args: Any, **kwargs: Any) -> TableQuery: ...
    def execute(self) -> QueryResult: ...


class SupabaseLike(Protocol):
    def table(self, name: str) -> TableQuery: ...


_client: SupabaseLike | None = None


def get_supabase() -> SupabaseLike:
    """Return a process-wide Supabase client (lazy)."""
    global _client
    if _client is None:
        from supabase import create_client

        url = os.getenv("SUPABASE_URL", "")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY", "")
        if not url or not key:
            raise RuntimeError("SUPABASE_URL and SUPABASE_KEY required")
        _client = create_client(url, key)
    return _client


def set_supabase(client: SupabaseLike | None) -> None:
    """Override client (tests)."""
    global _client
    _client = client


class PlayerRepository:
    """Read player aggregates and persist calculated_ttv rows."""

    def __init__(self, client: SupabaseLike | None = None) -> None:
        self.db = client or get_supabase()

    def get_player(self, player_id: UUID) -> dict[str, Any] | None:
        res = (
            self.db.table("players")
            .select("*")
            .eq("id", str(player_id))
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return rows[0] if rows else None

    def list_match_logs(self, player_id: UUID, limit: int = 40) -> list[dict[str, Any]]:
        res = (
            self.db.table("match_logs")
            .select("*")
            .eq("player_id", str(player_id))
            .order("match_date", desc=True)
            .limit(limit)
            .execute()
        )
        return list(res.data or [])

    def get_latest_contract(self, player_id: UUID) -> dict[str, Any] | None:
        res = (
            self.db.table("contracts")
            .select("*")
            .eq("player_id", str(player_id))
            .order("updated_at", desc=True)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return rows[0] if rows else None

    def list_injuries(self, player_id: UUID) -> list[dict[str, Any]]:
        res = (
            self.db.table("injuries")
            .select("*")
            .eq("player_id", str(player_id))
            .order("injury_date", desc=True)
            .execute()
        )
        return list(res.data or [])

    def get_latest_valuation(self, player_id: UUID) -> dict[str, Any] | None:
        res = (
            self.db.table("calculated_ttv")
            .select("*")
            .eq("player_id", str(player_id))
            .order("calculated_at", desc=True)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        return rows[0] if rows else None

    def insert_valuation(self, row: dict[str, Any]) -> dict[str, Any]:
        res = self.db.table("calculated_ttv").insert(row).execute()
        data = res.data or []
        if isinstance(data, list) and data:
            return data[0]
        return row
