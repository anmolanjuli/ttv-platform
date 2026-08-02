"""Fuzzy player-name matching against known player roster."""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Sequence
from uuid import UUID


@dataclass(frozen=True)
class PlayerRef:
    id: UUID | None
    name: str


@dataclass(frozen=True)
class EntityHit:
    player: PlayerRef
    score: float
    matched_span: str


_WORD = re.compile(r"[A-Za-z][A-Za-z\-']+")


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_name(a), normalize_name(b)).ratio()


def extract_candidate_spans(text: str) -> list[str]:
    """Pull likely person-name spans (1–3 capitalized tokens)."""
    tokens = _WORD.findall(text)
    spans: list[str] = []
    for i, tok in enumerate(tokens):
        if not tok[0].isupper():
            continue
        spans.append(tok)
        if i + 1 < len(tokens) and tokens[i + 1][0].isupper():
            spans.append(f"{tok} {tokens[i + 1]}")
        if (
            i + 2 < len(tokens)
            and tokens[i + 1][0].isupper()
            and tokens[i + 2][0].isupper()
        ):
            spans.append(f"{tok} {tokens[i + 1]} {tokens[i + 2]}")
    # Also scan full text for exact roster substrings later in matcher
    return spans


class PlayerEntityExtractor:
    """Match free text against a player name list (fuzzy + substring)."""

    def __init__(
        self,
        players: Sequence[PlayerRef],
        *,
        min_score: float = 0.86,
    ) -> None:
        self.players = list(players)
        self.min_score = min_score
        self._by_norm = {normalize_name(p.name): p for p in self.players}

    def match_text(self, text: str) -> list[EntityHit]:
        if not text or not self.players:
            return []
        hits: dict[str, EntityHit] = {}

        # Exact / substring presence of full roster names
        lower = text.lower()
        for player in self.players:
            n = normalize_name(player.name)
            if len(n) >= 4 and n in lower:
                hits[n] = EntityHit(player=player, score=1.0, matched_span=player.name)

        for span in extract_candidate_spans(text):
            best: EntityHit | None = None
            for player in self.players:
                score = similarity(span, player.name)
                # Prefer surname-only hits when span is a token of the name
                parts = normalize_name(player.name).split()
                if normalize_name(span) in parts and len(span) >= 4:
                    score = max(score, 0.90)
                if score < self.min_score:
                    continue
                if best is None or score > best.score:
                    best = EntityHit(player=player, score=score, matched_span=span)
            if best is not None:
                key = normalize_name(best.player.name)
                prev = hits.get(key)
                if prev is None or best.score > prev.score:
                    hits[key] = best
        return sorted(hits.values(), key=lambda h: h.score, reverse=True)

    def primary_player(self, text: str) -> PlayerRef | None:
        matches = self.match_text(text)
        return matches[0].player if matches else None
