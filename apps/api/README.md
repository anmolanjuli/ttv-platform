# TTV API (FastAPI)

Python 3.11+ valuation engine for True Transfer Value v3.0 (Phase 1 MVP).

## Setup

```bash
cd apps/api
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

## Run tests

```bash
cd apps/api
pytest -q
pytest tests/test_news.py -q
```

## News Hub

```bash
# GET /v1/news — curated RSS (credibility + 6h player clusters)
uvicorn app.main:app --reload --port 8000
# then: curl http://127.0.0.1:8000/v1/news
```

## Deploy (zero-cost)

- **API (Render):** `apps/api/render.yaml` — start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Web (Vercel):** `apps/web/vercel.json` + set `NEXT_PUBLIC_API_BASE_URL`
- Env templates: `apps/api/.env.example`, `apps/web/.env.example`
- Health ping: `GET /health` (includes `uptime_seconds` for keep-alive)

## Ingestion env vars

```bash
# Required for live sync (unit tests mock these)
set SUPABASE_URL=...
set SUPABASE_SERVICE_ROLE_KEY=...
set APIFOOTBALL_API_KEY=...
```

## Seed & back-test

```bash
cd apps/api

# Preview seed payloads (no DB write)
python -m scripts.seed_data --dry-run

# Upsert into Supabase (needs SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY)
python -m scripts.seed_data

# Run §4 MAPE back-test (men ≤12%, women ≤18%; deadline ±2 excluded)
python -m scripts.run_backtest
python -m scripts.run_backtest --json

pytest tests/test_backtest.py -q
```

```bash
cd apps/api
uvicorn app.main:app --reload --port 8000
```

- `GET /health` — liveness
- `POST /v1/valuate` — sporting TTV calculation
- `GET /v1/players/{player_id}` — profile + logs + contract + injuries
- `POST /v1/players/{player_id}/calculate` — compute & persist `calculated_ttv`
