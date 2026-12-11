# RET-32 / S1-14 - Record account creation in the audit log
- Date: 2026-12-12
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-32-account-audit-log` / not opened yet

## What I changed
- Added `AuditLog` (`db_table = "audit_log"`) to `backend/accounts/models.py` matching `docs/sprint1/diagrams/RetaraERD.pdf` (`AUDIT_LOG`):
  - Fields: `actor_user` (`ForeignKey` to `settings.AUTH_USER_MODEL`, `on_delete=SET_NULL`, `null=True`, `blank=True`), `action` (`CharField(60)` with `AuditLog.Action.ACCOUNT_CREATED`), `entity_type` (`CharField(60)`), `entity_id` (`BigIntegerField`, nullable), `ip_address` (`GenericIPAddressField`, nullable -> PostgreSQL `inet`), `changes` (`JSONField(default=dict)` -> PostgreSQL `jsonb`), `created_at` (`DateTimeField(auto_now_add=True)`).
  - Indexes: `auditlog_entity_idx`, `auditlog_actor_created_idx`, `auditlog_action_created_idx`.
- Generated additive migration `backend/accounts/migrations/0007_auditlog.py` depending on `accounts.0006_clinic_pharmacy_doctor` (existing migrations `0001`–`0006` untouched).
- Registered `AuditLogAdmin` in `backend/accounts/admin.py` with all fields read-only and `has_add_permission` / `has_change_permission` / `has_delete_permission` returning `False`.
- Wired atomic audit logging into `SuperAdminAccountCreateView.post()` in `backend/accounts/views.py` using `_client_ip(request)` inside `transaction.atomic()`. Captures actor, `account_created`, `entity_type="user"`, `entity_id=user.id`, `ip_address`, and non-sensitive `changes` (`username`, `email`, `role`, `organization_type`, `organization_id`, `organization_name`, `must_change_password`), never storing plaintext passwords.
- Added `AuditLogModelTests` (1 test) and audit-log assertions across `SuperAdminAccountCreateTests` in `backend/accounts/tests.py`.
- Updated `docs/database/retara.dbml` (`AUDIT_LOG`) and `docs/api/admin.md`.

## Files touched
- `backend/accounts/models.py`
- `backend/accounts/admin.py`
- `backend/accounts/views.py`
- `backend/accounts/tests.py`
- `backend/accounts/migrations/0007_auditlog.py` (new)
- `docs/database/retara.dbml`
- `docs/api/admin.md`
- `docs/ai/worklog/2026-12-12-umar-S1-14-audit-log-account-creation.md` (new)

## How to run and verify
Against PostgreSQL 16 (`retara-db` via `docker compose up -d db`, using `config.settings`):
- `backend\.venv\Scripts\python.exe backend\manage.py check`: passed (`System check identified no issues (0 silenced).`).
- `backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run`: passed (`No changes detected`).
- `backend\.venv\Scripts\python.exe backend\manage.py migrate`: passed (`Applying accounts.0007_auditlog... OK`).
- `backend\.venv\Scripts\python.exe backend\manage.py test accounts --verbosity=2`: passed (`Ran 61 tests in 121.765s — OK`).

## Decisions and assumptions
- Used `on_delete=models.SET_NULL` (`null=True, blank=True`) on `AuditLog.actor_user` so audit history survives even if an actor user is removed later.
- Recorded `entity_type="user"` with `entity_id=user.id` and placed the linked `organization_type`, `organization_id`, and `organization_name` inside `changes` so one immutable row captures the full Super Admin creation event atomically.

## Problems met and how they were fixed
- Caught and removed duplicate `Table AUDIT_LOG` blocks in `docs/database/retara.dbml` before running the final checks.

## Open issues / next steps
- Wire `AuditLog` entries for login/logout/lockout (`AUTH-02`) and other admin/doctor actions (`ADM-06` / `CLN-02`) in their respective tickets.
- Build the Super Admin account-creation UI (`RET-31 / S1-13`).
