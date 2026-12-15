# chore/abdullah-connect-landing - Connect landing page to frontend app
- Date: 2026-12-16
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `chore/abdullah-connect-landing`

## Step 0 inspection summary
- Dev ports before changes: `landing/` ran on default Next.js port `3000`, `frontend/` on `3000`, `backend/` on `8000`, `ai-services/app/main.py` existed (`8001`).
- `landing/lib/site.ts` previously hard-coded `APP_URL = "https://app.retara.com"` and `LOGIN_URL = `${APP_URL}/login``.
- `frontend/app/` already had `/login`, `/signup`, `/dashboard`, `/change-password`, `/forgot-password`, `/reset-password`, and `/verify-email`.
- `frontend/app/page.tsx` already redirected to `/login`, so it was left untouched.
- `scripts/` and `.gitattributes` did not exist yet.

## What I changed
- **Ports (`landing/`)**: updated `landing/package.json` `dev` and `start` scripts to pass `-p 3001` (`frontend/` stays on `3000`, `backend/` on `8000`, `ai-services/` documented on `8001`).
- **Landing -> Frontend links (`landing/`)**:
  - Added `landing/.env.local.example` (`NEXT_PUBLIC_APP_URL=http://localhost:3000`) and local `landing/.env.local` (git-ignored via `landing/.gitignore`).
  - Updated `landing/lib/site.ts` with `resolveAppUrl()` reading `process.env.NEXT_PUBLIC_APP_URL`, stripping trailing slashes, falling back to `http://localhost:3000` in dev, and throwing a clear error in `NODE_ENV === "production"` if missing. Exported `APP_URL`, `LOGIN_URL`, `SIGNUP_URL`, and `HAS_SIGNUP = true`.
  - Updated `landing/components/Navbar.tsx`, `landing/components/EyeScroll.tsx`, and `landing/components/Footer.tsx` so "Open the app" / "Open the App" controls use plain `<a href={LOGIN_URL}>` in the same tab (no `target="_blank"`), while in-page `#how-it-works` links remain unchanged.
- **Frontend -> Landing links (`frontend/`)**:
  - Added `frontend/.env.local.example` (`NEXT_PUBLIC_LANDING_URL=http://localhost:3001`) and added `NEXT_PUBLIC_LANDING_URL=http://localhost:3001` to git-ignored `frontend/.env.local`.
  - Created `frontend/lib/links.ts` exporting `LANDING_URL` with the same dev fallback (`http://localhost:3001`), trailing-slash strip, and production-build throw when missing.
  - Updated `frontend/components/auth/RetaraLogo.tsx` (plain `<a>` for external `http(s)://` URLs, `<Link>` for internal paths) and `frontend/components/auth/AuthShell.tsx` (`href={LANDING_URL}` on both mobile and desktop logos across `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/verify-email`, `/change-password`). Signed-in dashboard screens were not linked to landing.
- **One-command dev runner (`scripts/dev.sh` & `.gitattributes`)**:
  - Created `.gitattributes` with `*.sh text eol=lf`.
  - Created `scripts/dev.sh` (LF, executable): detects `backend/.venv/Scripts/python(.exe)` or `backend/.venv/bin/python`, verifies PostgreSQL is reachable on `127.0.0.1:5432`, starts `backend` (`[api]`), `frontend` (`[app]`), `landing` (`[site]`), and optionally `ai-services` (`[ai]`, with `--with-ai` when `ai-services/app/main.py` exists), and traps `SIGINT`/`SIGTERM`/`EXIT` to stop all child processes and port listeners cleanly.
- **Docs**: updated `README.md`, `AGENTS.md`, `docs/ai/ARCHITECTURE.md`, and `docs/ai/DECISIONS.md` (`D-017`).

## Files touched
- `.gitattributes` (new)
- `scripts/dev.sh` (new)
- `landing/package.json`
- `landing/.env.local.example` (new; plus git-ignored `landing/.env.local`)
- `landing/lib/site.ts`
- `landing/components/Navbar.tsx`
- `landing/components/EyeScroll.tsx`
- `landing/components/Footer.tsx`
- `frontend/.env.local.example` (plus git-ignored `frontend/.env.local`)
- `frontend/lib/links.ts` (new)
- `frontend/components/auth/RetaraLogo.tsx`
- `frontend/components/auth/AuthShell.tsx`
- `README.md`
- `AGENTS.md`
- `docs/ai/ARCHITECTURE.md`
- `docs/ai/DECISIONS.md`
- `docs/ai/worklog/2026-12-16-abdullah-connect-landing.md` (new)

*(Note: `git status` also shows uncommitted AUTH-11 follow-up files from the prior task on this working tree: `docs/ai/worklog/2026-12-16-abdullah-AUTH-11-forced-password-change.md`, `frontend/app/change-password/page.tsx`, `frontend/components/auth/ChangePasswordForm.tsx`, plus pre-existing `frontend/AGENTS.md`, `landing/AGENTS.md`, `frontend/next-env.d.ts`.)*

## How to run and verify
- `cd frontend && npm run lint`: **passed** (exit `0`).
- `cd landing && npm run lint`: **failed** (exit `1`) on 2 pre-existing `react-hooks/set-state-in-effect` errors in `landing/components/EyeScroll.tsx:171` and `landing/components/ScreenGallery.tsx:67` (unrelated to this task) and 2 `<img>` warnings (`EyeScroll.tsx:88`, `HowItWorks.tsx:73`).
- `cd landing && npm run build` (with `.env.local`): **passed** (exit `0`).
- `cd frontend && npm run build` (with `.env.local`): **passed** (exit `0`).
- `cd landing && npm run build` (without `NEXT_PUBLIC_APP_URL`): **failed as expected** with `Error: NEXT_PUBLIC_APP_URL is required in production builds. Set it in landing/.env.local or your deployment environment.`
- `cd frontend && npm run build` (without `NEXT_PUBLIC_LANDING_URL`): **failed as expected** with `Error: NEXT_PUBLIC_LANDING_URL is required in production builds. Set it in frontend/.env.local or your deployment environment.`
- `cd landing && NEXT_PUBLIC_APP_URL=https://app.retara.com npm run build` (with `.env.local` temporarily moved aside): **passed**; `.next/server/app/index.html` contained `app.retara.com` and zero `localhost` references.
- `bash scripts/dev.sh` integration test:
  - `http://localhost:3001` -> `200`, contains `href="http://localhost:3000/login"`, no `:8000` or `/api/` references in landing HTML.
  - `http://localhost:3000/login` -> `200`, contains `href="http://localhost:3001"` on the Retara logo.
  - `http://localhost:3000/api/health/` -> `{"status":"ok","service":"retara-backend"} [200]`.
  - Stopping `scripts/dev.sh` with `SIGTERM` left no listening processes on ports `3000`, `3001`, or `8000` (`netstat -ano`).

## Decisions and assumptions
- `HAS_SIGNUP` in `landing/lib/site.ts` is set to `true` (not `false`) because `frontend/app/signup` already exists in the repo.
- `docs/ai/DECISIONS.md` already had `D-012` through `D-016`, so the landing separation decision was recorded as `D-017` instead of overwriting `D-012`.
- No new npm or Python dependencies were added.

## Problems met and how they were fixed
- On Windows Git Bash, `taskkill //PID "$pid" //T //F` using MSYS2 PIDs did not terminate reparented `node.exe` listeners immediately on signal. Updated `scripts/dev.sh` to resolve `/proc/$pid/winpid`, separate `SIGINT`/`SIGTERM` (`cleanup; exit 0`) from `EXIT`, and clean up any remaining listeners on ports `3000`, `3001`, `8000` (and `8001` with `--with-ai`) via `netstat -ano` + `taskkill`.

## Open issues / next steps
- Pre-existing `react-hooks/set-state-in-effect` lint errors in `landing/components/EyeScroll.tsx` and `landing/components/ScreenGallery.tsx` were left untouched per task scope.
