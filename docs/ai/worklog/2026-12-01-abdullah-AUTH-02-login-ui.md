# AUTH-02 (S1-4) - Secure login, error states, signup screen, and dashboard stub
- Date: 2026-12-01
- Member: Abdullah Javed
- AI tool and account: Antigravity
- Branch / PR: `feature-login` / pending PR

## What I changed
**Note: The authentication API is mocked (`NEXT_PUBLIC_AUTH_MOCK=true`) because the backend auth endpoints do not exist yet.**

- Implemented CSS custom properties and typography (`Inter` via `next/font/google`) in `frontend/app/globals.css` and `frontend/app/layout.tsx`, matching the Retara Figma screens (`#1040D0` primary cobalt blue, `#C84818` secondary burnt orange for retinal showcase/warnings, `#EFF5FE` showcase surface, thin `1px` borders, 4/8px spacing scale).
- Created `frontend/lib/api/auth.ts`: strict TypeScript client (no `any`) implementing `login`, `logout`, `getMe`, `registerAccount`, `ensureCsrfCookie`, and `apiFetch` using relative `/api/auth/...` URLs, `credentials: "include"`, `X-CSRFToken` fetched via `GET /api/auth/csrf/`, global `401` redirect to `/login?reason=expired` (for authenticated requests), exact role display label mapping (`Super Admin`, `Clinic Administrator`, `Doctor`, `Pharmacy User`, `Patient`), and full mock-mode simulation (`NEXT_PUBLIC_AUTH_MOCK=true`) without `localStorage` or `sessionStorage`.
- Created `frontend/proxy.ts` (Next.js 16 Proxy convention) as a UX-only route guard redirecting unauthenticated requests to `/dashboard` (missing `sessionid` cookie) to `/login`.
- Built the shared Figma split-screen shell (`frontend/components/auth/AuthShell.tsx`, `AuthShell.module.css`, `RetaraLogo.tsx`, `AuthShowcaseFloat.tsx`) with an optimized WebP retinal fundus visual (`frontend/public/images/fundus-retina.webp`) and lazy Motion (`motion/react` `LazyMotion` + `domAnimation` + `m`) respecting `prefers-reduced-motion`.
- Built `frontend/app/login/page.tsx` and `frontend/components/auth/LoginForm.tsx` supporting:
  - Skeleton check on `GET /api/auth/me/` (redirects to `/dashboard` or `/change-password` when already signed in).
  - `?reason=expired` session-expired banner and `?registered=1` account-created banner.
  - `"Username or email"` (`autocomplete="username"`) and `"Password"` (`autocomplete="current-password"`) with accessible show/hide toggle, `"Remember me"`, `"Forgot password?"` link to `/forgot-password`, and `"Create an account"` link to `/signup`.
  - Client-side trimmed required validation under each field, submitting spinner/locked state, generic `401` invalid credentials alert with two-cycle shake and focus management, `423` locked account alert with live countdown (`retry_after_seconds`) and animated countdown bar (submit auto-re-enables at 0), `403` disabled account alert, `429` rate limit alert, network/server error alert with `"Try again"`, and success checkmark transition.
- Built `frontend/app/signup/page.tsx` and `frontend/components/auth/SignupForm.tsx` matching the Figma "Create your account" screen (`Full name`, `Email address`, `Password` with live requirements checklist, Terms/Privacy agreement checkbox, and sign-in link).
- Built `frontend/app/dashboard/page.tsx` and `frontend/components/dashboard/DashboardStub.tsx` showing the header styled after the workspace header (`Signed in as <username> (<Role>)` and `Log out` button calling `POST /api/auth/logout/`).
- Updated `frontend/app/page.tsx` to redirect `/` to `/login`.
- Documented `NEXT_PUBLIC_AUTH_MOCK=true` in `frontend/.env.local.example` and configured `frontend/.env.local`.

## Files touched
- `frontend/.env.local.example` (created, gitignored by `.env*`)
- `frontend/.env.local` (created, gitignored by `.env*`)
- `frontend/package.json` & `frontend/package-lock.json` (added `motion`)
- `frontend/proxy.ts`
- `frontend/lib/api/auth.ts`
- `frontend/app/globals.css`
- `frontend/app/layout.tsx`
- `frontend/app/page.tsx`
- `frontend/app/login/page.tsx`
- `frontend/app/signup/page.tsx`
- `frontend/app/dashboard/page.tsx`
- `frontend/components/auth/RetaraLogo.tsx`
- `frontend/components/auth/AuthShowcaseFloat.tsx`
- `frontend/components/auth/AuthShell.tsx`
- `frontend/components/auth/AuthShell.module.css`
- `frontend/components/auth/AuthField.tsx`
- `frontend/components/auth/AuthForm.module.css`
- `frontend/components/auth/LoginForm.tsx`
- `frontend/components/auth/SignupForm.tsx`
- `frontend/components/dashboard/DashboardStub.tsx`
- `frontend/components/dashboard/DashboardStub.module.css`
- `frontend/public/images/fundus-retina.webp`
- `docs/ai/worklog/2026-12-01-abdullah-AUTH-02-login-ui.md`

## How to run and verify
- `npx next typegen` (from `frontend`): passed (`Types generated successfully`).
- `npm run lint` (from `frontend`): passed (0 errors, 0 warnings).
- `tsc -p frontend/tsconfig.json --noEmit`: passed (0 errors).
- `npm run build` (from `frontend`): passed (routes `/`, `/dashboard`, `/login`, `/signup`, and `Proxy (Middleware)` compiled cleanly).
- HTTP route verification against `next start -p 3005`:
  - `GET /` -> `307` (`Location: /login`)
  - `GET /dashboard` (no `sessionid` cookie) -> `307` (`Location: /login`)
  - `GET /login` -> `200`
  - `GET /login?reason=expired` -> `200`
  - `GET /signup` -> `200`

## Decisions and assumptions
- **Mock mode cookie marker**: In `NEXT_PUBLIC_AUTH_MOCK=true`, `lib/api/auth.ts` sets and clears a lightweight `sessionid` cookie (`SameSite=Lax`) on mock login/logout without using `localStorage` or `sessionStorage`, allowing `proxy.ts` and `getMe()` to behave identically to real cookie-based sessions during local testing.
- **Sign up screen included**: Per user request alongside AUTH-02, built `/signup` matching the Figma "Create your account" screen; `registerAccount` uses mock simulation when `NEXT_PUBLIC_AUTH_MOCK=true` and `POST /api/auth/register/` otherwise.
- **Login identifier label**: Used `"Username or email"` (`autocomplete="username"`) per the AUTH-02 contract so both usernames (like `"demo"`) and email addresses work naturally.

## Problems met and how they were fixed
- Initial `eslint` run flagged `react-hooks/set-state-in-effect` in `DashboardStub.tsx` and `@next/next/no-location-assign-relative-destination` in `lib/api/auth.ts`. Refactored the initial effect in `DashboardStub.tsx` to perform async state updates after `await` and switched `redirectToExpiredLogin` to `window.location.replace`.
- `PageProps<"/login">` required running `next typegen` so `.next/types` included `/login` before `tsc --noEmit`.
- Interactive browser DevTools verification could not connect because Chrome remote debugging was not active in the environment; build, lint, typecheck, and SSR/proxy HTTP checks all ran and passed.

## Open issues / next steps
- Run manual visual & interactive verification in Chrome (360, 768, 1024, and 1440 px) using the test checklist, as automated Chrome DevTools connection was unavailable.
- When Django backend auth endpoints (`AUTH-01`, `AUTH-02`, `AUTH-03`, `AUTH-11`) are ready, set `NEXT_PUBLIC_AUTH_MOCK=false` in `frontend/.env.local` and test against `http://localhost:8000`.
