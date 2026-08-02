-- =============================================================================
-- TTV (True Transfer Value) — Production PostgreSQL Schema
-- Document Reference: TTV Technical Spec v3.0 (Phase 1 MVP)
-- Target: Supabase (PostgreSQL) free tier
-- =============================================================================
-- Prerequisites (Supabase SQL editor or migration runner):
--   1. Enable extensions: pgcrypto (gen_random_uuid), pg_cron
--   2. Execute this script once against the project database
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_cron";

-- -----------------------------------------------------------------------------
-- players
-- Core player identity, positional profile, and club linkage.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS players (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                TEXT NOT NULL,
    birth_date          DATE NOT NULL,
    gender              TEXT NOT NULL CHECK (gender IN ('male', 'female')),
    primary_position    TEXT NOT NULL,
    secondary_positions TEXT[] NOT NULL DEFAULT '{}',
    nationality         TEXT NOT NULL,
    current_club_id     UUID,  -- club registry deferred; nullable UUID for Phase 1
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE players IS 'Player master records for TTV Phase 1 MVP.';
COMMENT ON COLUMN players.gender IS 'Constrained to male | female per TTV v3.0.';
COMMENT ON COLUMN players.secondary_positions IS 'Text array of alternate positions.';
COMMENT ON COLUMN players.current_club_id IS 'Optional club reference (UUID); clubs table not required in Phase 1 scaffold.';

-- -----------------------------------------------------------------------------
-- contracts
-- Contract expiration and remaining term for commercial / sporting valuation.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS contracts (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id         UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    expiration_date   DATE NOT NULL,
    remaining_months  INTEGER NOT NULL CHECK (remaining_months >= 0),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE contracts IS 'Player contract terms used for commercial TTV and free-agency windows.';
COMMENT ON COLUMN contracts.expiration_date IS 'Contract end date; indexed for expiration queries.';
COMMENT ON COLUMN contracts.remaining_months IS 'Months remaining on contract at last update.';

-- -----------------------------------------------------------------------------
-- injuries
-- Medical tracking: injury dates, duration, and recurrence flags.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS injuries (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id        UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    injury_date      DATE NOT NULL,
    body_part        TEXT NOT NULL,
    duration_days    INTEGER NOT NULL CHECK (duration_days >= 0),
    is_recurring     BOOLEAN NOT NULL DEFAULT false,
    recurrence_type  TEXT,  -- e.g. same_site, contralateral; NULL when not recurring
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT injuries_recurrence_consistency CHECK (
        (is_recurring = false AND recurrence_type IS NULL)
        OR (is_recurring = true AND recurrence_type IS NOT NULL)
    )
);

COMMENT ON TABLE injuries IS 'Medical / availability history feeding injury risk into sporting TTV.';
COMMENT ON COLUMN injuries.is_recurring IS 'True when this injury is flagged as a recurrence.';
COMMENT ON COLUMN injuries.recurrence_type IS 'Required when is_recurring = true.';

-- -----------------------------------------------------------------------------
-- match_logs
-- Positional stats per match (source for per-90 aggregates):
--   xG, xA, progressive actions, tackles, errors leading to shots, etc.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS match_logs (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id                UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    match_date               DATE NOT NULL,
    minutes_played           INTEGER NOT NULL CHECK (minutes_played >= 0 AND minutes_played <= 120),
    xg                       NUMERIC(8, 4) NOT NULL DEFAULT 0 CHECK (xg >= 0),
    xa                       NUMERIC(8, 4) NOT NULL DEFAULT 0 CHECK (xa >= 0),
    progressive_passes       INTEGER NOT NULL DEFAULT 0 CHECK (progressive_passes >= 0),
    progressive_carries      INTEGER NOT NULL DEFAULT 0 CHECK (progressive_carries >= 0),
    tackles                  INTEGER NOT NULL DEFAULT 0 CHECK (tackles >= 0),
    blocks                   INTEGER NOT NULL DEFAULT 0 CHECK (blocks >= 0),
    interceptions            INTEGER NOT NULL DEFAULT 0 CHECK (interceptions >= 0),
    dribbled_past            INTEGER NOT NULL DEFAULT 0 CHECK (dribbled_past >= 0),
    errors_leading_to_shot   INTEGER NOT NULL DEFAULT 0 CHECK (errors_leading_to_shot >= 0),
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE match_logs IS 'Per-match positional stats; purge rows older than 36 months via purge_old_match_logs().';
COMMENT ON COLUMN match_logs.xg IS 'Expected goals (xG) for the match.';
COMMENT ON COLUMN match_logs.xa IS 'Expected assists (xA) for the match.';
COMMENT ON COLUMN match_logs.progressive_passes IS 'Progressive passes completed.';
COMMENT ON COLUMN match_logs.progressive_carries IS 'Progressive carries completed.';
COMMENT ON COLUMN match_logs.errors_leading_to_shot IS 'Defensive errors that led to an opponent shot.';

-- -----------------------------------------------------------------------------
-- calculated_ttv
-- Algorithm outputs: Sporting TTV, Commercial TTV, Full Valuation,
-- confidence interval margin, confidence score, algorithm version.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS calculated_ttv (
    id                           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    player_id                    UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    sporting_ttv                 NUMERIC(14, 2) NOT NULL CHECK (sporting_ttv >= 0),
    commercial_ttv               NUMERIC(14, 2) NOT NULL CHECK (commercial_ttv >= 0),
    full_ttv                     NUMERIC(14, 2) NOT NULL CHECK (full_ttv >= 0),
    confidence_interval_margin   NUMERIC(14, 2) NOT NULL CHECK (confidence_interval_margin >= 0),
    confidence_score             NUMERIC(5, 4) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    algorithm_version            TEXT NOT NULL DEFAULT 'v3.0',
    calculated_at                TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE calculated_ttv IS 'Persisted TTV valuation outputs per algorithm run (v3.0 Phase 1).';
COMMENT ON COLUMN calculated_ttv.sporting_ttv IS 'Sporting True Transfer Value component.';
COMMENT ON COLUMN calculated_ttv.commercial_ttv IS 'Commercial True Transfer Value component.';
COMMENT ON COLUMN calculated_ttv.full_ttv IS 'Full combined valuation.';
COMMENT ON COLUMN calculated_ttv.confidence_interval_margin IS 'Absolute margin around full_ttv for the CI band.';
COMMENT ON COLUMN calculated_ttv.confidence_score IS 'Model confidence in [0, 1].';
COMMENT ON COLUMN calculated_ttv.algorithm_version IS 'Algorithm version tag; defaults to v3.0.';

-- =============================================================================
-- Indices on high-query columns: player_id, match_date, expiration_date
-- =============================================================================

CREATE INDEX IF NOT EXISTS idx_contracts_player_id
    ON contracts (player_id);

CREATE INDEX IF NOT EXISTS idx_contracts_expiration_date
    ON contracts (expiration_date);

CREATE INDEX IF NOT EXISTS idx_injuries_player_id
    ON injuries (player_id);

CREATE INDEX IF NOT EXISTS idx_match_logs_player_id
    ON match_logs (player_id);

CREATE INDEX IF NOT EXISTS idx_match_logs_match_date
    ON match_logs (match_date);

CREATE INDEX IF NOT EXISTS idx_match_logs_player_id_match_date
    ON match_logs (player_id, match_date DESC);

CREATE INDEX IF NOT EXISTS idx_calculated_ttv_player_id
    ON calculated_ttv (player_id);

CREATE INDEX IF NOT EXISTS idx_calculated_ttv_calculated_at
    ON calculated_ttv (calculated_at DESC);

CREATE INDEX IF NOT EXISTS idx_players_current_club_id
    ON players (current_club_id)
    WHERE current_club_id IS NOT NULL;

-- =============================================================================
-- Free-tier safety: purge match_logs older than 36 months (≈ keep under 500MB)
-- =============================================================================

CREATE OR REPLACE FUNCTION purge_old_match_logs()
RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    -- Delete match logs older than 36 months from the run date
    DELETE FROM match_logs
    WHERE match_date < (CURRENT_DATE - INTERVAL '36 months');

    GET DIAGNOSTICS deleted_count = ROW_COUNT;

    RAISE NOTICE 'purge_old_match_logs: deleted % row(s) older than 36 months', deleted_count;
    RETURN deleted_count;
END;
$$;

COMMENT ON FUNCTION purge_old_match_logs() IS
    'Deletes match_logs with match_date older than 36 months to control Supabase free-tier storage.';

-- -----------------------------------------------------------------------------
-- pg_cron schedule: every Sunday at midnight (UTC)
-- Idempotent: unschedules an existing job with the same name, then re-schedules.
-- -----------------------------------------------------------------------------
DO $$
DECLARE
    existing_jobid BIGINT;
BEGIN
    SELECT jobid INTO existing_jobid
    FROM cron.job
    WHERE jobname = 'purge-old-match-logs-weekly'
    LIMIT 1;

    IF existing_jobid IS NOT NULL THEN
        PERFORM cron.unschedule(existing_jobid);
    END IF;

    PERFORM cron.schedule(
        'purge-old-match-logs-weekly',
        '0 0 * * 0',  -- Sunday 00:00 UTC
        $$SELECT purge_old_match_logs();$$
    );
END;
$$;

-- =============================================================================
-- End of TTV Phase 1 MVP schema
-- =============================================================================
