# retara
AI-powered eye-screening platform: fundus and front-eye image analysis, hybrid RAG assistant, doctor booking and pharmacy integration (FYP).

## Run everything

### Ports

| App | Directory | Dev Port | Purpose |
| --- | --- | --- | --- |
| Landing | `landing/` | `3001` | Marketing site (`http://localhost:3001`) |
| Frontend | `frontend/` | `3000` | Product app: login, sign-up, dashboards (`http://localhost:3000`) |
| Backend | `backend/` | `8000` | Django REST API (`http://localhost:8000`) |
| AI Services | `ai-services/` | `8001` | FastAPI AI service (`--with-ai`, `http://localhost:8001`) |

### Environment files

Create `.env.local` in both Next.js apps from their examples before running:

- `landing/.env.local` (from `landing/.env.local.example`):
  - `NEXT_PUBLIC_APP_URL=http://localhost:3000` — base URL of the product app used by "Open the app" / sign-in links.
- `frontend/.env.local` (from `frontend/.env.local.example`):
  - `NEXT_PUBLIC_LANDING_URL=http://localhost:3001` — base URL of the marketing site used by the auth screen logo links.
  - `NEXT_PUBLIC_AUTH_MOCK=false` — set `true` only if running frontend without Django.
  - `BACKEND_URL=http://localhost:8000` — Next.js `/api/*` proxy target.

### Start all services

1. Start PostgreSQL:
   ```bash
   docker compose up -d
   ```
2. Start backend, frontend, and landing together (Git Bash on Windows, or macOS/Linux):
   ```bash
   bash scripts/dev.sh
   ```
   Pass `--with-ai` to also start `ai-services/` on port `8001`.

### Production builds

- Set `NEXT_PUBLIC_APP_URL` in the `landing/` deployment environment (e.g. `https://app.retara.com`).
- Set `NEXT_PUBLIC_LANDING_URL` in the `frontend/` deployment environment (e.g. `https://retara.com`).
- `NEXT_PUBLIC_*` values are inlined at build time by Next.js, so changing them requires a rebuild (`npm run build`). Production builds fail if these variables are missing.
