"""Credibility scoring for News Hub sources (TTV Spec v3.0 §5)."""

from __future__ import annotations

from urllib.parse import urlparse

# Spec §5 fixed scores
SCORE_OFFICIAL = 1.0
SCORE_TIER1 = 0.85
SCORE_TIER2 = 0.70
SCORE_RUMOR = 0.40

# Domain fragments → score (longest / most specific match wins via ordered checks)
OFFICIAL_DOMAINS = frozenset(
    {
        "arsenal.com",
        "chelseafc.com",
        "liverpoolfc.com",
        "manutd.com",
        "mancity.com",
        "tottenhamhotspur.com",
        "fcbarcelona.com",
        "realmadrid.com",
        "bayern.de",
        "psg.fr",
        "juventus.com",
    }
)

TIER1_DOMAINS = frozenset(
    {
        "bbc.co.uk",
        "bbc.com",
        "skysports.com",
        "theathletic.com",
        "nytimes.com",  # Athletic parent
    }
)

TIER2_DOMAINS = frozenset(
    {
        "goal.com",
        "transfermarkt.com",
        "transfermarkt.co.uk",
        "espn.com",
        "reuters.com",
    }
)

RUMOR_DOMAINS = frozenset(
    {
        "twitter.com",
        "x.com",
        "facebook.com",
        "instagram.com",
        "thesun.co.uk",
        "mirror.co.uk",
        "dailymail.co.uk",
        "sportbible.com",
    }
)


def normalize_domain(url_or_domain: str) -> str:
    text = (url_or_domain or "").strip().lower()
    if "://" not in text and "/" not in text:
        host = text
    else:
        parsed = urlparse(text if "://" in text else f"https://{text}")
        host = (parsed.netloc or parsed.path).lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _domain_matches(host: str, known: frozenset[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in known)


def credibility_score(source_url_or_domain: str) -> float:
    """Assign §5 credibility score from source domain."""
    host = normalize_domain(source_url_or_domain)
    if not host:
        return SCORE_RUMOR
    if _domain_matches(host, OFFICIAL_DOMAINS):
        return SCORE_OFFICIAL
    if _domain_matches(host, TIER1_DOMAINS):
        return SCORE_TIER1
    if _domain_matches(host, TIER2_DOMAINS):
        return SCORE_TIER2
    if _domain_matches(host, RUMOR_DOMAINS):
        return SCORE_RUMOR
    return SCORE_RUMOR


def credibility_label(score: float) -> str:
    if score >= SCORE_OFFICIAL:
        return "official"
    if score >= SCORE_TIER1:
        return "tier1"
    if score >= SCORE_TIER2:
        return "tier2"
    return "rumor"
