# TTV Web (Next.js 14)

TypeScript + Tailwind frontend for True Transfer Value dashboards.

## Setup

```bash
cd apps/web
npm install
```

## Develop

```bash
# Terminal A — API
cd apps/api
.\.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000

# Terminal B — Web
cd apps/web
npm run dev
```

Open http://localhost:3000

Optional: `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`

## Deploy (Vercel)

1. Import `apps/web` as the Vercel project root (or set Root Directory to `apps/web`).
2. Copy `.env.example` → set `NEXT_PUBLIC_API_BASE_URL` to your Render API URL.
3. `vercel.json` is already configured for Next.js.

## Tests

```bash
cd apps/web
npm test
```
