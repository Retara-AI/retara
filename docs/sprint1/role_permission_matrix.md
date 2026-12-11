# Role and permission matrix — Sprint 1

Scope: AUTH-05 (S1-6, S1-7, S1-8) and the patient sign-up flow AUTH-01 (S1-9, S1-10).
Roles are stored in `accounts_role` and use these exact names/codes:

| Role | Code |
|---|---|
| Super Admin | `super_admin` |
| Clinic Administrator | `clinic_admin` |
| Doctor | `doctor` |
| Pharmacy User | `pharmacy_user` |
| Patient | `patient` |

## Role-to-workspace matrix

| Role | Workspace | Frontend route | Backend API |
|---|---|---|---|
| Patient | Patient workspace | `/dashboard/patient` | `GET /api/workspaces/patient/` |
| Doctor | Doctor workspace | `/dashboard/doctor` | `GET /api/workspaces/doctor/` |
| Clinic Administrator | Clinic admin workspace | `/dashboard/clinic-admin` | `GET /api/workspaces/clinic-admin/` |
| Pharmacy User | Pharmacy workspace | `/dashboard/pharmacy` | `GET /api/workspaces/pharmacy/` |
| Super Admin | Super admin workspace | `/dashboard/super-admin` | `GET /api/workspaces/super-admin/` |
| Visitor (no session) | Sign-in, sign-up, verify email | `/login`, `/signup`, `/verify-email` | `POST /api/auth/register/`, `GET /api/auth/verify-email/` |

`/dashboard` resolves the signed-in user's role and redirects to the matching workspace.
Any workspace route or workspace API call for a different role returns HTTP 403.

## Action permissions

| Action | Allowed role | Rule |
|---|---|---|
| Open own workspace page | That role | `WorkspaceShell` calls the role-guarded API; a mismatch renders the 403 state |
| Call own workspace API | That role | `IsPatient` / `IsDoctor` / `IsClinicAdmin` / `IsPharmacyUser` / `IsSuperAdmin` |
| Call another role's workspace API | Nobody | DRF `PermissionDenied` → HTTP 403 with `{"code": "forbidden"}` |
| Call any workspace API without a session | Visitor | HTTP 401 with `{"code": "not_authenticated"}` |
| Patient sign-up (`POST /api/auth/register/`) | Visitor | Terms **and** privacy consent required; duplicate email rejected; password ≥ 12 chars with a number and symbol |
| Verify email (`GET /api/auth/verify-email/?token=…`) | Visitor | Single-use token, valid for 24 hours; activates the patient account |
| Sign in before verifying email | Patient | HTTP 403 with `{"code": "email_not_verified"}` |
| Sign in as another role | That role | Existing session + CSRF rules from AUTH-02 apply |

## Guard implementation

### Backend (`backend/accounts/permissions.py`)

- `ROLE_LABELS` / `ROLE_WORKSPACES` / `WORKSPACES_BY_SLUG` define the role → workspace mapping and navigation.
- `user_role_code(user)` resolves `request.user.role.code` safely.
- `RolePermission` base class + `IsPatient`, `IsDoctor`, `IsClinicAdmin`, `IsPharmacyUser`, `IsSuperAdmin`
  are DRF permission classes. Denial is HTTP 403 (`forbidden`).
- `RoleRequiredMixin` and `role_required(*codes)` guard function-based / class-based views outside DRF.
- `BaseWorkspaceView` returns the workspace definition only after the role permission class passes.

### Frontend (`frontend/`)

- `lib/api/auth.ts` exposes `ROLE_WORKSPACE_SLUGS`, `workspaceSlugForRole()`, and `getWorkspace(slug)`.
- `components/dashboard/WorkspaceShell.tsx` renders the five shells (sidebar navigation, summary cards,
  safety disclaimer) and shows an explicit 403 panel with a link back to the user's own workspace.
- `components/dashboard/DashboardRedirect.tsx` sends `/dashboard` to the role-specific route.
- `proxy.ts` is a UX-only session-cookie guard for `/dashboard/:path*`; the backend remains the
  authoritative authorization layer for every API call.

## Verification

| Check | Command | Expected |
|---|---|---|
| Backend tests | `python manage.py test --settings=config.test_settings` | 26 tests pass |
| Frontend lint | `cd frontend && npm run lint` | No errors |
| Frontend build | `cd frontend && npm run build` | Build succeeds; `/dashboard/[workspace]` and `/verify-email` routes emitted |

Table 1: Role and permission matrix for Sprint 1 (AUTH-05, S1-6, S1-7, S1-8).
