# [Project Name TBD] — Transfer Data Hub, Product Spec (v1.0)

**Type:** Website (public feed) + Twitter account, no native app
**Owner:** Rajesh
**Status:** Pre-build, spec locked for v1
**Origin note:** This spec supersedes the earlier "True Transfer Value (TTV)" v3.0 document. That version specified a fully algorithmic valuation engine (weighted scoring formula, back-testing framework, commercial value model, scraped data pipeline). This v1 deliberately does none of that — see §4.

---

## 1. One-Line Pitch

A public, permanent, structured data record for football transfers — presenting the facts (age, league, stats, contract, trophies) side by side with the transfer fee, without collapsing it into a single computed "value" number. Built manually at first, refined over time.

## 2. Problem / Positioning

Transfer discourse today lives in threads that get buried (Reddit, Twitter hot takes) or behind a single opaque number (Transfermarkt market value) with no visible reasoning. This project's differentiation is **permanence and transparency**: every transfer gets a durable, public entry showing the underlying data a reader can evaluate themselves — not a verdict, not a hidden formula, not a post that disappears in a day. History builds up naturally over time as entries are published; no upfront import of historical transfers.

**Explicitly not the pitch:** "our algorithm knows the true value." The pitch is: "here's the data that plausibly matters, presented consistently and honestly, improved as we go."

## 3. v1 Scope — What Ships

### 3.1 Core Loop
1. Rajesh manually creates a transfer entry: player, position, age, from/to club, league (of both clubs), transfer fee, contract length remaining at time of move.
2. Rajesh manually enters the stat set (§3.2) sourced from public sites.
3. Entry publishes to the public feed, most recent first, with a visible "last updated" date.
4. Entry is shared to Twitter with a link back to the site.

### 3.2 Data Fields (v1, locked)

**Core factors:**
- Age
- League tier (of buying and selling club — reuse the 5-tier structure from the original TTV doc as a labeling convention only, not as a coefficient in a formula)
- Contract situation (months remaining at time of transfer)

**Stats (all confirmed freely available via FBref / Transfermarkt / Wikipedia):**
- Trophies (league titles, national/continental honors)
- Goals — penalty vs. non-penalty split
- Penalty conversion rate
- Big chances missed / scored *(coverage inconsistent outside Tier 1 leagues — show "N/A" where unavailable rather than estimating)*
- Passing accuracy (accurate passes %)
- Assists
- Successful dribbles per 90

**Explicitly excluded from v1 (see §4):**
- Distance/ground covered per game — not freely available at required coverage
- Any sentiment/perception score — too subjective to source or defend consistently
- Any single computed valuation number — no formula collapses these into a score in v1

### 3.3 Volume & League Scope
- **Top 5 leagues only** (Premier League, La Liga, Serie A, Bundesliga, Ligue 1) for v1 — narrows sourcing effort and matches Rajesh's deepest domain knowledge.
- **Top 10 transfers per transfer window** (not more) — sized to be realistically sustainable at 10-15 hrs/week of manual entry, cross-checking across multiple sources, alongside other commitments.
- Cadence is inherently seasonal (transfer windows, not weekly) — no obligation to publish outside windows; a natural, honest cadence rather than a forced one.

### 3.4 History
- No historical backfill in v1. History accumulates naturally as entries are published over successive windows.
- Historical import (past seasons/transfers) is an explicit future option, not a v1 requirement — revisit only if there's a clear reason to (e.g., building out a comparison feature later).

## 4. Explicitly Out of Scope for v1 (deferred or cut)

| Item | Status | Why |
|---|---|---|
| Computed TTV score/formula | Cut for v1, possible v2+ | Requires validated weights this project doesn't have yet; presenting unvalidated numbers as authoritative undermines the "systematic and honest" positioning |
| Commercial value model | Cut for v1 | Same reasoning — adds complexity with no validation |
| Scraped data pipeline (FBref/Transfermarkt automated scraping) | Cut for v1 | Real legal/ToS exposure (see original TTV doc critique); manual entry avoids this entirely |
| News aggregation/credibility scoring engine | Cut for v1 | Separate product, not needed to test the core hypothesis |
| Sentiment / fan perception score | Cut, revisit only with a real measurement plan | Subjective, unmeasurable without dedicated tooling (social listening, surveys) |
| Distance covered / ground covered stat | Cut | Not freely available at required coverage |
| Watchlists, alerts, PDF export, comparison tool | Deferred to v2+ | Nice-to-haves once core format is validated |
| Back-testing / MAPE validation framework | N/A for v1 | Only relevant once there's a formula to validate — none exists in v1 |
| GDPR/CCPA compliance, cookie banners | Revisit at v2+ | Not meaningfully relevant until there's real traffic/tracking to govern |
| Reddit presence | Deferred | Don't launch a subreddit until there's enough content that it isn't visibly empty |

## 5. Distribution

- **Website** — source of truth, permanent public record of every entry.
- **Twitter/X** — primary discovery channel; each new entry gets posted with a link to the full site entry.
- **Reddit** — deferred until there's a real content backlog (see §4).

## 6. Data Model (high level)

**transfers**
- id (uuid, pk)
- player_name
- position
- age_at_transfer
- from_club, to_club
- from_league, to_league (tier-labeled)
- fee
- contract_months_remaining
- transfer_window (e.g. "Summer 2026")
- created_at, last_updated_at

**transfer_stats**
- id (uuid, pk)
- transfer_id (fk → transfers)
- trophies_league, trophies_national (counts or list)
- goals_penalty, goals_non_penalty
- penalty_conversion_rate
- big_chances_missed, big_chances_scored (nullable — "N/A" where uncovered)
- passing_accuracy
- assists
- dribbles_per_90

## 7. Technical Stack (all free-tier, reused from TimeCapsule)

| Layer | Choice | Why |
|---|---|---|
| Framework | Next.js | Familiar, matches existing skillset |
| Hosting | Vercel (free/hobby tier) | Same as TimeCapsule, no new tooling |
| DB | Supabase (free tier) | Simple relational model, no scraping/automation needed |
| Auth | None needed for v1 — single-author manual entry via a private admin view or direct DB entry | Public site has no user accounts; only Rajesh publishes |
| Data sourcing | Manual, cross-referenced from FBref, Transfermarkt, Wikipedia | No scraping infrastructure, no ToS/legal exposure |

Target cost: **$0/month** at this scale.

## 8. Success Criteria for v1

Before considering any v2 features (computed scoring, automation, watchlists, wider league coverage):
- At least one full transfer window's worth of entries (up to 10) published and shared.
- Real engagement signal from Twitter (replies, shares, discussion) — not vanity metrics, actual evidence people find the data useful or worth arguing with.
- Rajesh's own read after one window: is the manual entry workflow sustainable at 10-15 hrs/week, or does the stat set/volume need to shrink further?

## 9. Open Decisions (before build starts)

- Project name / branding (TTV name carries the old algorithmic framing — worth reconsidering given the repositioning to a data-presentation product).
- Exact UI treatment for "N/A" stats (big chances missed/scored gaps outside Tier 1) — how this is shown matters for credibility.
- Admin/entry workflow: simple internal form, or direct Supabase table editing for v1 (given single-author, low volume)?

---
*This spec reflects the repositioning from an algorithmic valuation engine (see superseded TTV v3.0 doc) to a manual, transparent data-presentation product. Any reintroduction of computed scoring, automated data sourcing, or sentiment analysis should be a deliberate, documented v2+ decision — not an in-flight addition during v1 build.*
