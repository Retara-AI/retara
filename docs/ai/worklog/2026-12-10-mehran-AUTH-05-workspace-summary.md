# AUTH-01 / AUTH-05 - Sprint 1 fixes: login origin, workspace dead-ends, password reset
- Date: 2026-12-10
- Member: Mehran Khan
- AI tool and account: OpenCode (opencode / MiMo)
- Branch / PR: mehran_sprint1_issues / not opened yet

Scope source: `MyWork.md` (AUTH-01: S1-9, S1-10; AUTH-05: S1-6, S1-7, S1-8, S1-23).

## What I changed

### 1. Summary cards are no longer hard-coded (S1-8)
- Removed the `WORKSPACE_HIGHLIGHTS` constant from
  `frontend/components/dashboard/WorkspaceShell.tsx`; the five shells were showing
  static `0` / `"Not started"` / `"Pending"` values that never came from the API.
- Added `ROLE_SUMMARY` to `backend/accounts/permissions.py` (card spec per role)
  and `build_summary()` / `_live_summary_value()` to `backend/accounts/views.py`.
- `GET /api/workspaces/<slug>/` now returns `workspace.summary`
  (`{key, label, value, caption, status}`), built on every request.
  - `status: "live"` — real DB count. Today only Super Admin `active_users`.
  - `status: "planned"` — backing table belongs to a ticket that has not landed,
    so `value` is `null` and the UI renders **"Coming soon"** instead of a fake `0`.
- Added `WorkspaceSummaryItem` / `SummaryStatus` to `frontend/lib/api/auth.ts`.

### 2. Sidebar items now say what they are (S1-8)
- Every non-dashboard sidebar item carries a **"Soon"** chip (repeated in the
  checklist card), and opens an explicit **"Coming in Sprint 2"** panel stating
  that nothing is loaded and the feature has its own ticket.
- Checklist heading switches to **"Still to be built"** with a note that none of
  the items fetch data yet, so nothing hides behind a spinner.

### 3. Login page froze on its skeleton (reported screenshot)
- `/login` rendered only the auth shell plus grey skeleton bars.
- Cause: Next.js 16 blocks dev resources whose origin is not the host it bound
  to. The app was opened at `127.0.0.1:3000` while the server was on
  `localhost:3000`, so **every script chunk returned 403** and the HMR websocket
  was refused. React never hydrated, so the SSR `checkingSession` skeleton stayed
  forever.
- Fix: `allowedDevOrigins: ["127.0.0.1", "localhost"]` in
  `frontend/next.config.ts`, plus a dev-server restart.

### 4. Every account failed to sign in from `127.0.0.1` (reported screenshot)
The second screenshot showed `dev_patient` / `dev-only-pass-123` rejected with
**"Account disabled — You do not have permission to access this resource."**

Root cause, reproduced with curl:

| `Origin` header | Result before fix |
|---|---|
| `http://127.0.0.1:3000` | **403 `forbidden`** |
| `http://localhost:3000` | 200 |
| none (what curl sends) | 200 |

- `CSRF_TRUSTED_ORIGINS` only listed `http://localhost:3000`. Django rejects any
  `POST` whose `Origin` is missing from that list, so login, register and logout
  all failed from `127.0.0.1` — for **every** role, which is why it looked like
  the accounts were broken.
- The rejection is a `PermissionDenied`, and `retara_exception_handler` rewrites
  that to the generic `{"code": "forbidden", ...}` message.
- `frontend/lib/api/auth.ts` then hard-coded `code: "account_disabled"` for
  **any** 403, so `LoginForm` titled it "Account disabled" and offered
  "Contact support".
- Fixes:
  - `CSRF_TRUSTED_ORIGINS` now defaults to
    `http://localhost:3000,http://127.0.0.1:3000`.
  - `login()` now forwards the backend's real `code`
    (`account_disabled` | `email_not_verified` | `forbidden`) instead of assuming
    a disabled account, so an unverified email no longer reads as "Account
    disabled" either.

### 5. Password reset (kept at Mehran's explicit request)
No ticket in `MyWork.md` covers this; it was requested directly during this
session and kept after confirming scope.

- `EmailToken.Purpose.PASSWORD_RESET` + `PASSWORD_RESET_TOKEN_TTL` (1 hour);
  `EmailToken.issue()` now takes a `ttl`.
- `POST /api/auth/password-reset/` — emails
  `{FRONTEND_URL}/reset-password?token=…`. Returns a **byte-identical `200` for
  known and unknown emails** so accounts cannot be enumerated; requesting a new
  link deletes older unused ones for that user.
- `POST /api/auth/password-reset/confirm/` — validates purpose / used / expiry,
  sets the password, marks the token used, and clears
  `failed_login_attempts` + `locked_until` so a locked-out user can get back in.
- Both throttled `auth_password_reset = 5/hour`.
- Frontend: `/forgot-password` and `/reset-password?token=…` pages with
  `ForgotPasswordForm` / `ResetPasswordForm`, reusing `AuthShell`, `AuthField`
  and `AuthForm.module.css`.
- `check_password_strength()` extracted in `serializers.py` so sign-up and reset
  share one password policy instead of two copies that could drift.
- The `Throttled` message in `exceptions.py` was "Too many sign-in attempts",
  which would have been wrong on the reset endpoints — made it generic.

### 6. Email verification page was stuck on the spinner (reported)
Reported as: "when user signup … a user can verify and it shows the loading page
instead of showing some sort of message".

The backend was never at fault — driving `GET /api/auth/verify-email/?token=…`
directly returns `200`. Three frontend defects, all in that path:

**(a) Permanent loading state.** `VerifyEmailStatus` guarded its effect with a
`startedRef`. Next.js 16 App Router has React Strict Mode **on by default**
(`node_modules/next/dist/docs/.../reactStrictMode.md`: *"Since Next.js 13.5.1,
Strict Mode is `true` by default with `app` router"*), and Strict Mode runs
`setup -> cleanup -> setup` on the same instance while refs persist:

1. run #1 sets `startedRef.current = true`, starts `verifyEmail()`, registers
   cleanup
2. cleanup sets `active = false`
3. run #2 hits `if (startedRef.current) return` and does nothing
4. run #1 resolves, sees `active === false`, returns — **no `setState` ever runs**

The component therefore stayed on `"loading"` forever. Fixed by dropping the ref
guard and keeping only the `active` cancellation flag, which is the correct
pattern: it cancels the stale run and lets run #2 complete.

**(b) A consumed link was reported as a failure.** The API answers `400
token_used`, which was rendered in the error panel titled "We couldn't verify
this link". A verify token is only marked used inside the same transaction that
sets `is_email_verified = True`, so `token_used` means *verified* — it occurs on
a refresh or a second click of the same link. It now resolves to the success
panel. This also became mandatory once (a) was fixed, because Strict Mode fires
the request twice and the loser receives `token_used`.

**(c) No confirmation after landing on login.** `VerifyEmailStatus` linked to
`/login?verified=1`, but `app/login/page.tsx` only read `reason` and
`registered`, so the flag was silently dropped and the user got a bare form.
`verified` is now read and rendered as a success banner, mirroring the existing
`registered` banner.

### 7. Sign-up name was validated, emailed once, then discarded (reported)
Reported as: confirm whether the full name typed at `/signup` is saved. It was
not. `RegisterSerializer.full_name` (required, trimmed, max 150) passed
validation, `RegisterView` used it in the verification email greeting
(`Hi {data['full_name']},`), and then dropped it — `create_user()` never received
it and `User` has no name column. Checked `User._meta` at runtime:
concrete fields are only `id, password, last_login, is_superuser, role,
created_by, username, email, is_active, is_email_verified, must_change_password,
failed_login_attempts, locked_until, created_at, updated_at`;
`has_full_name_field == False`. (Note: the auto-generated `username`, derived
from the email local part by `_unique_username`, is the login name — it was
never intended to hold the real name.)

Changes (migration + model + tests, per request):
- `User.full_name = CharField(max_length=150, blank=True, default="")`. Blank,
  **not** null, so seeded dev accounts and rows created before the column
  existed serialize as `""` and can never fail on a missing value.
- `RegisterView` passes `full_name=data["full_name"]`.
- `serialize_user()` returns `full_name`, which `LoginView` and `MeView` both
  use — login and `GET /api/auth/me/` now carry it.
- Frontend `AuthUser.full_name: string`, tolerant `parseAuthUser`, `MOCK_DEMO_USER`
  entry. **Nothing renders it yet**; displaying it would be a separate UI change.
- Migration `accounts/0005_user_full_name.py` (new file; no existing migration
  edited or removed). Applied to `db.sqlite3`.

### 8. Tests
- `WorkspaceSummaryTests` (3): every role returns three well-formed cards,
  planned cards are `null` and never `"0"`, `active_users` equals the real count
  and moves when a user is created.
- `CsrfTrustedOriginTests` (3): login succeeds from both loopback origins,
  still rejected from an untrusted origin, settings cover both loopbacks.
- `PasswordResetTests` (7): identical response for known/unknown email, full
  flow changes the password and signs in, single-use token, only the newest
  link works, expired token, unknown token, weak password leaves the password
  unchanged, reset clears a lockout.
- `RegistrationApiTests` additions (3): register persists the name (trimmed),
  `GET /api/auth/me/` returns `full_name`, accounts without a name serialize as
  blank not null. And `RegistrationApiTests.test_register_creates_patient…`
  already sent `full_name`, confirming it had simply been dropped.
  The pre-existing `AuthApiTests.test_login_success_and_query_count` expectation
  was updated with `"full_name": ""` because login payloads now include it.

## Files touched
- `backend/accounts/permissions.py` (`ROLE_SUMMARY`)
- `backend/accounts/views.py` (`build_summary`, `_live_summary_value`,
  `PasswordResetRequestView`, `PasswordResetConfirmView`, `BaseWorkspaceView`,
  `RegisterView.full_name`)
- `backend/accounts/serializers.py` (password-reset serializers,
  `check_password_strength`, `serialize_user.full_name`)
- `backend/accounts/models.py` (`Purpose.PASSWORD_RESET`, `PASSWORD_RESET_TOKEN_TTL`,
  `EmailToken.issue(ttl=…)`, `User.full_name`)
- `backend/accounts/urls.py` (2 routes)
- `backend/accounts/exceptions.py` (generic `Throttled` message)
- `backend/accounts/tests.py` (`WorkspaceSummaryTests`, `CsrfTrustedOriginTests`,
  `PasswordResetTests`, `RegistrationApiTests` full-name tests)
- `backend/accounts/migrations/0004_alter_emailtoken_purpose.py` (new)
- `backend/accounts/migrations/0005_user_full_name.py` (new)
- `backend/config/settings.py` (`CSRF_TRUSTED_ORIGINS`, `auth_password_reset`)
- `frontend/lib/api/auth.ts` (summary types, 403 code passthrough,
  `requestPasswordReset` / `confirmPasswordReset`, `AuthUser.full_name`)
- `frontend/components/dashboard/WorkspaceShell.tsx` + `.module.css`
- `frontend/components/auth/ForgotPasswordForm.tsx` (new)
- `frontend/components/auth/ResetPasswordForm.tsx` (new)
- `frontend/components/auth/VerifyEmailStatus.tsx` (Strict Mode fix,
  `token_used` -> success)
- `frontend/components/auth/LoginForm.tsx` (`verified` banner)
- `frontend/app/login/page.tsx` (reads `?verified=1`)
- `frontend/components/auth/AuthForm.module.css` (added `.disclaimer` — it was
  referenced by `SignupForm` but never defined, so it rendered unstyled)
- `frontend/app/forgot-password/page.tsx` (new)
- `frontend/app/reset-password/page.tsx` (new)
- `frontend/next.config.ts` (`allowedDevOrigins`)
- `docs/api/auth.md`, `docs/ai/DECISIONS.md` (D-013, D-014, D-015)
- `backend/config/local_sqlite_settings.py` (new, local-only run config — this
  machine has no PostgreSQL and no Docker)

Not committed on purpose: `frontend/AGENTS.md` and `frontend/next-env.d.ts` are
regenerated by `next dev` itself and are not part of this change.

## How to run and verify

Backend:
```
cd backend
.venv\Scripts\python.exe manage.py migrate --settings=config.local_sqlite_settings
.venv\Scripts\python.exe manage.py seed_dev_users --settings=config.local_sqlite_settings
.venv\Scripts\python.exe manage.py runserver --settings=config.local_sqlite_settings
.venv\Scripts\python.exe manage.py test --settings=config.test_settings
```
Result: `Ran 42 tests ... OK`; system check clean.

Frontend:
```
cd frontend
npm run lint
npx tsc --noEmit
npm run dev
```
Result: lint clean; `tsc` exit 0.

Login origin regression:
```
curl -H "Origin: http://127.0.0.1:3000" -H "Content-Type: application/json" \
     -H "X-CSRFToken: <token>" -b <cookie> \
     -d '{"identifier":"dev_patient","password":"dev-only-pass-123"}' \
     http://127.0.0.1:3000/api/auth/login/
```
Result before: `403 {"code":"forbidden",...}`. After: `200` with the user body.
All five `dev_*` accounts return `200` from `127.0.0.1`; an origin such as
`http://evil.example.com` still returns `403`.

Workspace:
- `GET /api/workspaces/super-admin/` → `active_users.value == "6"`,
  `clinics` / `pharmacies` are `value: null, status: "planned"`.
- `GET /api/workspaces/patient/` → all three cards `status: "planned"`, `null`.

Password reset, end to end through the proxy:
1. `POST /api/auth/password-reset/` with `patient@retara.local` → `200 reset_requested`
2. Same call with a non-existent email → `200`, **identical body**
3. `POST .../confirm/` with a short password → `400 weak_password`
4. `POST .../confirm/` with a strong password → `200 password_reset`
5. Login with the new password → `200`; with the old one → `401`
6. Replaying the same token → `400 token_used`
7. `/forgot-password` and `/reset-password?token=…` → `200`

Manual: open `http://127.0.0.1:3000`, sign in as `dev_superadmin` /
`dev-only-pass-123`. "Active users" shows a real count, "Eye clinics" and
"Pharmacies" show "Coming soon", every non-dashboard sidebar item shows a
"Soon" chip and opens the "Coming in Sprint 2" panel. Then use "Forgot
password?" on `/login`.

Email verification (the reported loading page):
1. Sign up at `/signup` with a fresh address.
2. Copy the `{FRONTEND_URL}/verify-email?token=…` link from the **Django
   terminal** (console `EMAIL_BACKEND`).
3. Open it → the spinner must resolve to **"Your email is verified"** within a
   second, not hang. This is the regression check for the Strict Mode fix.
4. Click **"Continue to sign in"** → `/login?verified=1` must show the green
   **"Email verified — Your account is active"** banner.
5. Refresh the same verify link → still the success panel (not
   "We couldn't verify this link"), because `token_used` now maps to success.
6. A made-up token still shows the error panel with "Request a new link"-style
   actions — only genuine failures are errors.

## Decisions and assumptions
- Scope is `MyWork.md` (AUTH-01 S1-9/S1-10, AUTH-05 S1-6/S1-7/S1-8/S1-23). The
  password-reset flow has **no ticket** in it and was kept only because Mehran
  asked for it explicitly and confirmed it after the scope audit — it should be
  raised with the team lead before the PR.
- Only counts backed by a table that already exists are marked `live`. Marking
  Clinic/Pharmacy/Doctor counts would require inventing those models (ADM-01 /
  DOC-01), which AGENTS.md rule 7 forbids.
- `summary.value` is a string so the API can serve counts and non-numeric states
  later without a schema change.
- Workspace response is a new dict (`{**workspace, "summary": …}`) so the shared
  `ROLE_WORKSPACES` config is never mutated.
- Sidebar items stay clickable on purpose: an explicit "Coming in Sprint 2"
  panel is clearer than a disabled control.
- Password reset never reveals whether an account exists; the UI must not claim
  it does either.
- Reset TTL is 1 hour (verification stays 24 hours) and the throttle is
  `5/hour`, stricter than login/register because each request sends an email.

## Problems met and how they were fixed
- **The verification spinner never resolved, and the backend looked innocent.**
  Driving the endpoint with curl returned `200`, so the failure had to be in the
  client. `VerifyEmailStatus` combined a `startedRef` guard with an `active`
  cancellation flag; under Next.js's default Strict Mode (`setup -> cleanup ->
  setup`, refs preserved) the guard makes run #2 no-op while run #1's `active`
  flag is already false, so `setState` is unreachable and the state never leaves
  `"loading"`. The ref was removed rather than "fixed", because the `active`
  flag alone is the pattern React documents for this.
- The second screenshot looked like a per-account failure. All five `dev_*`
  accounts returned `200` from curl, so the request itself was traced: adding
  `Origin: http://127.0.0.1:3000` turned a working login into `403`, and the
  dev log had been warning about blocked cross-origin dev resources all along.
- A test replaying the reset token after login got `403` instead of `400`:
  Django rotates the CSRF secret on `login()`, so the stored token was stale.
  Fixed by re-reading `client.cookies["csrftoken"]` after login, exactly as a
  browser would.
- The `auth_password_reset` throttle (`5/hour`) tripped mid-smoke-test and
  returned `429`; the in-memory cache is cleared whenever `runserver`
  autoreloads, so restarting the backend reset the counters for verification.
- `ForgotPasswordForm` / `ResetPasswordForm` initially referenced
  `styles.primaryActionLink`, which does not exist — switched to
  `inlineActionLink`. The missing `styles.disclaimer` turned out to be a
  pre-existing bug in `SignupForm` too, so the class was added once for both.
- `build_summary` is referenced by `BaseWorkspaceView` before it is defined in
  the module; harmless at runtime (resolved at call time), but the missing
  `typing.Any` import was added explicitly.

## Open issues / next steps
- **Password reset is outside `MyWork.md`** — confirm with the team lead before
  opening the PR, or it will read as scope creep.
- `must_change_password` is still not enforced in `WorkspaceShell` /
  `DashboardRedirect`, and `/change-password` is still 404 — AUTH-11.
- `/resend-verification` is still 404, and the verification email still only
  prints to the terminal (console `EMAIL_BACKEND`).
- Reset rate-limit is `5/hour` per IP; a demo that exercises it repeatedly will
  hit `429` (now with a correct, generic message).
- When ADM-01 / DOC-01 / S1-14 land, flip their cards in `ROLE_SUMMARY` from
  `planned` to `live` and register a query in `_live_summary_value()`.
