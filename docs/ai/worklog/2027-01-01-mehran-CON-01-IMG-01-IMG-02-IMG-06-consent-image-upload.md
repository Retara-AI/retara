# CON-01 / IMG-01 / IMG-02 / IMG-06 - Consent gate, image upload pipeline & secure storage
- Date: 2027-01-01
- Member: Mehran Khan
- AI tool and account: OpenCode (opencode / MiMo)
- Branch / PR: feature/mehran-CON-01-IMG-01-IMG-02-IMG-06-consent-image-upload / not opened yet (awaiting approval)

Scope source: `MyWork_Sprint2.md` (CON-01: S2-12, S2-13, S2-14; IMG-01: S2-17, S2-18, S2-19; IMG-02: S2-20, S2-21, S2-22; IMG-06: S2-15, S2-16). Plumbing only - no model/inference work; result-display logic untouched.

## What I changed
- **Consent model + API (S2-12, CON-01)**:
  - New `ImageAnalysisConsent` model (`user`, `version`, `granted_at`, unique per user+version) with `ANALYSIS_CONSENT_VERSION = "1.0"` constant - a version bump forces re-consent.
  - New `GET/POST /api/patient/consent/analysis/` (`PatientAnalysisConsentView`): GET reports consent status for the current version, POST records it idempotently (201 on create, 200 on repeat) and writes an `analysis_consent_granted` audit entry.
  - Existing signup `ConsentRecord` untouched (ai-services FK depends on it).
- **Consent gate (S2-13, CON-01)**:
  - `PatientScreeningValidateView` now returns `403 {"code": "consent_required"}` until consent for the current version exists; gate placed before any forwarding to ai-services.
  - Frontend `PatientScreeningFlow`: consent dialog's "Agree & continue" now records consent via API (disabled until checkbox, error display, saving state); on mount an already-granted consent skips the dialog; a `consent_required` rejection from the backend sends the patient back to the dialog.
- **Consent gate tests (S2-14)**: `PatientAnalysisConsentTests` (6 tests: auth/role enforcement, not-granted status, grant with date+version, idempotency+audit, CSRF, version-bump re-consent) and `test_upload_blocked_without_analysis_consent` in `PatientScreeningIntegrationTests`.
- **Secure private storage (S2-15, IMG-06)**:
  - New `EYE_SCAN_STORAGE_DIR` setting (default `ai-services/storage/uploads` - the agreed folder) in `config/settings.py`.
  - New `PatientScanImageView` at `GET /api/patient/screening/scans/<scan_id>/image/`: looks up the scan in ai-services' `eye_scan` table (or Django's `ScreeningUpload` after S2-17), allows only the owner or a Doctor, rejects path traversal outside the agreed folder, serves bytes inline with `Cache-Control: private, no-store`.
- **Storage tests (S2-16)**: `PatientScanImageAccessTests` (8 tests: anon 401, owner 200 with exact bytes, other patient 403, doctor 200, missing scan 404, traversal blocked, missing file 404, production HTTPS settings pinned in a subprocess with `DJANGO_DEBUG=false`).
- **Fundus upload API (S2-17, IMG-01)**:
  - New `ScreeningUpload` model (owner, consent FK, `image_type`, `eye_side`, mime, size, sha256, `storage_key`, `uploaded_at`) + migration `0012_screeningupload.py`.
  - New `POST /api/patient/screening/upload/` (`PatientScreeningUploadView`): patient-only, CSRF-enforced, consent-gated, accepts JPEG/PNG only (declared content type must match magic bytes) up to 10 MB, stores bytes under the agreed folder as `scans/<uuid>.<ext>` (same layout as ai-services `LocalImageStorage`), records sha256 + image type, writes a `screening_image_uploaded` audit entry, returns 201 with the record (no storage key leaked).
- **Upload page with progress and errors (S2-18, IMG-01)**:
  - `lib/api/screening.ts`: new `uploadScreeningImage()` using `XMLHttpRequest` for real upload progress (`fetch` cannot report upload progress), CSRF via `ensureCsrfCookie()`, same `ScreeningApiResult` shape as other calls.
  - `PatientScreeningFlow`: submit now uploads first with a real percent progress bar (S2-18), then runs the existing validation step unchanged; upload errors (too large, unsupported type, consent_required) are surfaced in the existing error alert; consent rejection returns to the dialog. Client-side accept list and copy aligned to the API contract (JPG/PNG only, 10 MB).
- **Front-eye image type (S2-20 / S2-21, IMG-02)**:
  - Upload API accepts `image_type` (`fundus` default, `front_eye`), validated against a whitelist, stored on the `ScreeningUpload` row ("image type is recorded" AC).
  - The existing front-eye tab on the upload page now actually sends `image_type` (it was cosmetic before).
- **Upload tests (S2-19 / S2-22)**: `PatientScreeningUploadTests` (13 tests: auth/CSRF, JPEG+PNG accepted & stored with sha256/audit, non-JPEG/PNG rejected, magic-byte mismatch rejected, >10 MB rejected 413, missing/empty file, consent gate, invalid image type, front-eye recorded + served via the access-controlled image endpoint, other patient 403 / doctor 200).

## Files touched
- `backend/accounts/models.py` (`ImageAnalysisConsent`, `ScreeningUpload`)
- `backend/accounts/migrations/0011_imageanalysisconsent.py` (new)
- `backend/accounts/migrations/0012_screeningupload.py` (new)
- `backend/accounts/views.py` (consent view, gate, upload view, image view)
- `backend/accounts/urls.py` (3 new routes)
- `backend/accounts/admin.py` (2 new admins)
- `backend/accounts/tests.py` (3 new test classes + gate test + consent in existing screening setUp)
- `backend/config/settings.py` (`EYE_SCAN_STORAGE_DIR`)
- `frontend/lib/api/screening.ts` (consent + upload functions)
- `frontend/components/patient/PatientScreeningFlow.tsx` (consent dialog wiring, upload progress, image_type)
- `frontend/components/patient/PatientScreeningFlow.module.css` (progress bar styles)

## How to run and verify
- Backend: `cd backend && ./.venv/Scripts/python.exe manage.py test --settings=config.test_settings` -> **179 tests, 176 pass**; the only 3 failures are the pre-existing `PasswordResetConcurrencyTests` SQLite "database table is locked" concurrency issue (also fails on untouched `org/main`, PostgreSQL-only behaviour).
- New classes alone: `PatientAnalysisConsentTests` (6 OK), `PatientScanImageAccessTests` (8 OK), `PatientScreeningUploadTests` (13 OK).
- Migration check: `python manage.py makemigrations --check --dry-run --settings=config.local_sqlite_settings` -> `No changes detected`.
- Frontend: `npm run lint` -> exit 0; `npx tsc --noEmit` -> exit 0.
- Manual (with servers running): patient logs in -> Screening -> consent dialog must appear once; "Agree & continue" then upload a JPG -> progress bar shows real percent -> validation step runs; re-entering skips the consent dialog. `curl` the upload endpoint without consent -> `403 consent_required`.

## Decisions and assumptions
- Consent is a **new model** (`ImageAnalysisConsent`), not the signup `ConsentRecord`: ai-services has an FK to `accounts_consentrecord`, and CON-01 needs its own date+version lifecycle.
- Uploads are recorded in Django's own `ScreeningUpload` table rather than writing into ai-services-owned `eye_scan` (Alembic-owned; `validation_status` etc. are inference concerns we are not building yet). The image endpoint serves both tables.
- Files are written to the **agreed folder** (`ai-services/storage/uploads`, layout `scans/<uuid>.<ext>`) mirroring ai-services' `LocalImageStorage`, so ai-services rules ("never store images outside the agreed folder") hold and S2-15's read path works for both sources.
- JPEG/PNG only for the new upload API per IMG-01 AC; frontend accept list/copy narrowed from webp accordingly (the older validate endpoint is untouched).
- Upload happens **before** the existing validation call in the flow; validation/result behaviour is unchanged (no inference logic added or removed).
- HTTPS is already enforced by production settings (HSTS, secure cookies, `X-Forwarded-Proto`); S2-16 pins it with a subprocess test instead of re-configuring it.
- No trained model yet: uploaded images are stored with no analysis result; the "AI analysis (pending)" step in the UI stays pending.

## Problems met and how were they fixed
- Gate broke 2 existing screening tests (they upload without consent) -> granted consent in their `setUp` and added an explicit no-consent blocking test.
- Windows temp-dir cleanup failed while a `FileResponse` still held the file open -> tests drain and close streaming responses.
- Temp path uses the 8.3 short name (`MEHRAN~1`) -> path-containment assert uses `Path.resolve().is_relative_to(...)` instead of string prefix.
- Full-suite runs tripped login throttling (429) in the new test classes -> added `cache.clear()` in `setUp`, matching existing classes.
- PowerShell pipeline masks exit codes -> verified with `$LASTEXITCODE` (0).

## Open issues / next steps
- **No commit/push/PR yet** - awaiting explicit approval. PR link when approved: `https://github.com/Retara-AI/retara/pull/new/feature/mehran-CON-01-IMG-01-IMG-02-IMG-06-consent-image-upload` (body should include `Closes` links for RET-95/96/97/98 if the team maps them that way).
- **Actual hours** for S2-12..S2-22 still need to be posted as Jira comments (subtask "Done when"); estimates are 4/4/3 (CON-01), 6/5/3 (IMG-01), 4/4/2 (IMG-02), 5/3 (IMG-06) hours.
- `PasswordResetConcurrencyTests` still fails on SQLite locally - pre-existing, needs a team decision (PostgreSQL-only test marker or skip).
- Double storage note: the flow stores the image via the new upload API *and* the existing validate path stores it again in ai-services during validation. Harmless (same folder, private), but worth consolidating when the model/inference ticket lands.
- Summary endpoint (`PatientScreeningSummaryView`) still counts only ai-services `eye_scan` rows; `ScreeningUpload` rows are not included (no ticket asked for it - flag if the team wants it).
