# RET-150 / SD-AUTH-09 - Sequence diagram for AUTH-09 (Resend verification email)
- Date: 2026-12-21
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `docs/RET-150-sd-auth-09-sequence-diagram` / PR not opened yet

## What I changed
- Created the Sprint 2 diagram folder `docs/Member Reports/Umar Reports/Sprint2/diagrams/`.
- Authored `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-AUTH-09-resend-verification-email.md` matching the Sprint 1 `D-03` template (metadata header, Participant / Lifeline Glossary, embedded PNG + italic figure caption, collapsible Mermaid source, step-by-step narrative walkthrough, Error & Alternative Paths table, and codebase alignment notes).
- Rendered `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-AUTH-09-resend-verification-email.png` (`337,473` bytes, white background, scale `2`) via `@mermaid-js/mermaid-cli` using local Chrome.
- Covered the full `AUTH-09` flow grounded in the real Retara architecture (`Next.js` -> `Django REST API` -> `PostgreSQL DB` / `Email Service`):
  - Clicking `"Resend verification email"` on `/verify-email` (`VerifyEmailStatus`), CSRF cookie check (`GET /api/auth/csrf/`), and `POST /api/auth/verify-email/resend/`.
  - Request validation and `ScopedRateThrottle` check (`429 too_many_requests` with `Retry-After` guidance).
  - Account-enumeration-safe neutral `200 OK` when the email is unknown or already verified.
  - Atomic invalidation of previous unused `EmailToken(purpose="verify")` rows, generation of a new `secrets.token_urlsafe(32)` token (`EMAIL_VERIFICATION_TOKEN_TTL = 24h`), `send_mail(..., fail_silently=False)`, and rollback on SMTP/backend failure (`503 email_delivery_failed`).
  - Old link rejection (`400 invalid_token` / `expired_token`) and new link verification (`200 email_verified` setting `used_at`, `is_email_verified=True`, `is_active=True`).
- Documented an important codebase caveat for Sprint 2 implementation: `frontend/components/auth/VerifyEmailStatus.tsx` currently treats `code: "token_used"` as success, so `AUTH-09` should invalidate old unused tokens by deleting them or expiring `expires_at` (or adding a distinct revocation code) rather than setting `used_at`.

## Files touched
- `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-AUTH-09-resend-verification-email.md` (new)
- `docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-AUTH-09-resend-verification-email.png` (new)
- `docs/ai/worklog/2026-12-21-umar-RET-150-sd-auth-09-resend-verification-email.md` (new)

## How to run and verify
- Rendered PNG via `npx --yes @mermaid-js/mermaid-cli -p <puppeteer-config.json> -i <sd-auth-09.mmd> -o "docs/Member Reports/Umar Reports/Sprint2/diagrams/SD-AUTH-09-resend-verification-email.png" -b white -s 2`: exited `0`, generated `337,473`-byte PNG.
- Visually inspected `SD-AUTH-09-resend-verification-email.png` to confirm readable labels, clean `alt` blocks, and numbered steps `1`–`41`.
- Verified `git diff --check` and `git status -s` to confirm zero backend/frontend source files were modified.

## Decisions and assumptions
- Followed the Sprint 1 `D-03` structure (`docs/Member Reports/Umar Reports/Sprint1/diagrams/D-03-account-creation-sequence.md`) by providing both an embedded rendered PNG and a collapsible Mermaid source block.
- Clearly marked `POST /api/auth/verify-email/resend/` and throttle scope `auth_resend_verification` as proposed Sprint 2 additions, while accurately referencing existing Sprint 1 models (`EmailToken`), views (`VerifyEmailView`, `RegisterView`), exception handling (`retara_exception_handler`), and `VerifyEmailStatus.tsx`.

## Problems met and how they were fixed
- `@mermaid-js/mermaid-cli` failed to launch bundled `chrome-headless-shell` (`ver. 158.0.8127.88` not downloaded in Puppeteer cache). Passed a scratch Puppeteer config pointing to the local Chrome installation (`C:\Program Files\Google\Chrome\Application\chrome.exe`) to render the PNG cleanly.

## Open issues / next steps
- Implement `POST /api/auth/verify-email/resend/`, `auth_resend_verification` throttle rate with `Retry-After` response header/message, and the `"Resend verification email"` UI in the Sprint 2 `AUTH-09` implementation ticket.
