"""Pydantic row models and FBref / API-Football → schema transformers.

Column names align with packages/database/schema.sql:
  players, match_logs, injuries, contracts.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

# FBref column abbreviations → match_logs schema fields (§3)
FBREF_METRIC_MAP: dict[str, str] = {
    "Date": "match_date",
    "Min": "minutes_played",
    "xg": "xg",
    "xG": "xg",
    "xa": "xa",
    "xA": "xa",
    "PrgP": "progressive_passes",
    "PrgC": "progressive_carries",
    "Tkl": "tackles",
    "Blocks": "blocks",
    "Int": "interceptions",
    "Lost": "dribbled_past",
    "Challenges Lost": "dribbled_past",
    "Err": "errors_leading_to_shot",
}


class PlayerRow(BaseModel):
    """Insert/upsert payload for `players`."""

    name: str
    birth_date: date
    gender: Literal["male", "female"] = "male"
    primary_position: str
    secondary_positions: list[str] = Field(default_factory=list)
    nationality: str
    current_club_id: UUID | None = None
    external_fbref_id: str | None = None
    external_apifootball_id: int | None = None


class MatchLogRow(BaseModel):
    """Insert payload for `match_logs`."""

    player_id: UUID
    match_date: date
    minutes_played: int = Field(ge=0, le=120)
    xg: float = Field(default=0.0, ge=0)
    xa: float = Field(default=0.0, ge=0)
    progressive_passes: int = Field(default=0, ge=0)
    progressive_carries: int = Field(default=0, ge=0)
    tackles: int = Field(default=0, ge=0)
    blocks: int = Field(default=0, ge=0)
    interceptions: int = Field(default=0, ge=0)
    dribbled_past: int = Field(default=0, ge=0)
    errors_leading_to_shot: int = Field(default=0, ge=0)


class InjuryRow(BaseModel):
    """Insert payload for `injuries`."""

    player_id: UUID
    injury_date: date
    body_part: str
    duration_days: int = Field(ge=0)
    is_recurring: bool = False
    recurrence_type: str | None = None


class ContractRow(BaseModel):
    """Insert/upsert payload for `contracts`."""

    player_id: UUID
    expiration_date: date
    remaining_months: int = Field(ge=0)


def _parse_date(value: Any) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date: {value!r}")


def _as_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "" or value == "NA":
        return default
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return default


def _as_int(value: Any, default: int = 0) -> int:
    return int(round(_as_float(value, float(default))))


def map_fbref_keys(raw: dict[str, Any]) -> dict[str, Any]:
    """Rename FBref keys (PrgP, Err, …) to match_logs column names."""
    mapped: dict[str, Any] = {}
    for key, value in raw.items():
        target = FBREF_METRIC_MAP.get(key, FBREF_METRIC_MAP.get(key.strip(), key))
        if target.endswith("_ignored"):
            continue
        mapped[target] = value
    return mapped


def transform_fbref_match_row(raw: dict[str, Any], player_id: UUID) -> MatchLogRow:
    """Convert one FBref match-log dict into a MatchLogRow."""
    m = map_fbref_keys(raw)
    return MatchLogRow(
        player_id=player_id,
        match_date=_parse_date(m.get("match_date") or m.get("Date")),
        minutes_played=min(120, max(0, _as_int(m.get("minutes_played", 0)))),
        xg=max(0.0, _as_float(m.get("xg"))),
        xa=max(0.0, _as_float(m.get("xa"))),
        progressive_passes=max(0, _as_int(m.get("progressive_passes"))),
        progressive_carries=max(0, _as_int(m.get("progressive_carries"))),
        tackles=max(0, _as_int(m.get("tackles"))),
        blocks=max(0, _as_int(m.get("blocks"))),
        interceptions=max(0, _as_int(m.get("interceptions"))),
        dribbled_past=max(0, _as_int(m.get("dribbled_past"))),
        errors_leading_to_shot=max(0, _as_int(m.get("errors_leading_to_shot"))),
    )


def transform_apifootball_player(raw: dict[str, Any]) -> PlayerRow:
    """Map API-Football player JSON into a PlayerRow."""
    player = raw.get("player") or raw
    birth = player.get("birth") or {}
    birth_date_raw = birth.get("date") or player.get("birth_date")
    if not birth_date_raw:
        raise ValueError("API-Football player missing birth date")
    pos = (player.get("position") or raw.get("position") or "Unknown").strip()
    return PlayerRow(
        name=str(player.get("name") or player.get("firstname", "")).strip(),
        birth_date=_parse_date(birth_date_raw),
        gender="male" if str(player.get("gender", "male")).lower() != "female" else "female",
        primary_position=pos,
        secondary_positions=list(player.get("secondary_positions") or []),
        nationality=str(player.get("nationality") or "Unknown"),
        external_apifootball_id=player.get("id"),
    )


def transform_apifootball_injury(
    raw: dict[str, Any], player_id: UUID
) -> InjuryRow:
    """Map API-Football injury/fixture absence JSON into an InjuryRow."""
    injury = raw.get("player") or raw
    injury_date = _parse_date(
        raw.get("date") or injury.get("injury_date") or raw.get("fixture", {}).get("date")
    )
    body_part = str(
        injury.get("reason") or injury.get("type") or raw.get("reason") or "unspecified"
    )
    duration = _as_int(injury.get("duration_days") or raw.get("duration_days") or 0)
    is_recurring = bool(injury.get("is_recurring") or raw.get("is_recurring") or False)
    recurrence_type = injury.get("recurrence_type") or raw.get("recurrence_type")
    if is_recurring and not recurrence_type:
        recurrence_type = "same_site"
    if not is_recurring:
        recurrence_type = None
    return InjuryRow(
        player_id=player_id,
        injury_date=injury_date,
        body_part=body_part,
        duration_days=max(0, duration),
        is_recurring=is_recurring,
        recurrence_type=recurrence_type,
    )


def transform_apifootball_contract(
    raw: dict[str, Any], player_id: UUID, as_of: date | None = None
) -> ContractRow:
    """Map contract JSON (expiration) into a ContractRow with remaining_months."""
    exp = _parse_date(raw.get("contract_until") or raw.get("expiration_date"))
    today = as_of or date.today()
    months = max(0, (exp.year - today.year) * 12 + (exp.month - today.month))
    if exp.day < today.day and months > 0:
        months -= 1
    return ContractRow(
        player_id=player_id,
        expiration_date=exp,
        remaining_months=max(0, months),
    )
