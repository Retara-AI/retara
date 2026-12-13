# RET-31 / S1-13 - Build Super Admin account-creation pages
- Date: 2026-12-12
- Member: Muhammad Umar Zarar
- AI tool and account: Antigravity (Gemini)
- Branch / PR: `feature/RET-31-super-admin-account-page` / not opened yet

## What I changed
- Added typed `createSuperAdminAccount(...)` helper and error codes (`email_taken`, `username_taken`, `invalid_role`, `email_delivery_failed`) in `frontend/lib/api/auth.ts`, calling `POST /api/admin/accounts/` with `credentials: "include"` and `X-CSRFToken` via `apiFetch`.
- Extended `frontend/proxy.ts` matcher to include `/super-admin/:path*`.
- Created `frontend/components/super-admin/SuperAdminShell.tsx` and `SuperAdminShell.module.css`:
  - Client-side `super_admin` guard (`getMe` -> redirects unauthenticated users to `/login?reason=expired` and non-`super_admin` users to `/dashboard/<own-slug>`).
  - Left white sidebar with Retara logo (`EYE CARE, CONNECTED`), `Super admin workspace / Platform administration` card, and navigation links (`Dashboard`, `Eye clinics`, `Pharmacies`, `Audit logs`, `System settings`).
  - Top bar with breadcrumb, `Search Retara...` input, and Super Admin identity + `Sign out` button.
- Created `frontend/components/super-admin/OrganizationDirectory.tsx` used by both `/super-admin/clinics` (`clinic_admin`) and `/super-admin/pharmacies` (`pharmacy_user`):
  - Table displaying only ERD/API-backed columns (`organization.name` + `#id`, `user.full_name` + `user.email` + `@username`, and `Active` / `Pending password change` status badges), search filtering, and empty state.
  - `Add eye clinic` and `Add pharmacy branch` modals with strictly the 4 ERD/API-backed fields (`name`, `full_name`, `email`, auto-suggested & editable `username`), the `"Secure access from day one"` callout box, client-side validation, backend error display inside the modal, confirmation banner on `201 Created`, and prepending newly created records to the table.
- Created App Router pages:
  - `frontend/app/super-admin/page.tsx` (`Platform overview` matching the Figma visual style with explicit preview labels and navigation cards into Eye clinics and Pharmacies).
  - `frontend/app/super-admin/clinics/page.tsx`
  - `frontend/app/super-admin/pharmacies/page.tsx`
  - `frontend/app/super-admin/audit/page.tsx`
  - `frontend/app/super-admin/settings/page.tsx`
- PR review fix — unified `super_admin` routing to `/super-admin`:
  - Added `roleToPath(role)` in `frontend/lib/api/auth.ts` returning `/super-admin` for `super_admin` and `/dashboard/<slug>` for all other roles.
  - Updated `LoginForm.tsx` (existing session check and post-login redirect), `DashboardRedirect.tsx`, `WorkspaceShell.tsx`, and `SuperAdminShell.tsx` to use `roleToPath(...)`.
  - Removed `"super-admin"` from `WORKSPACE_SLUGS` in `frontend/app/dashboard/[workspace]/page.tsx` and added an immediate server-side `redirect("/super-admin")` when `/dashboard/super-admin` is visited directly.

## Files touched
- `frontend/lib/api/auth.ts`
- `frontend/proxy.ts`
- `frontend/components/auth/LoginForm.tsx`
- `frontend/components/dashboard/DashboardRedirect.tsx`
- `frontend/components/dashboard/WorkspaceShell.tsx`
- `frontend/app/dashboard/[workspace]/page.tsx`
- `frontend/components/super-admin/SuperAdminShell.tsx` (new)
- `frontend/components/super-admin/SuperAdminShell.module.css` (new)
- `frontend/components/super-admin/OrganizationDirectory.tsx` (new)
- `frontend/app/super-admin/page.tsx` (new)
- `frontend/app/super-admin/clinics/page.tsx` (new)
- `frontend/app/super-admin/pharmacies/page.tsx` (new)
- `frontend/app/super-admin/audit/page.tsx` (new)
- `frontend/app/super-admin/settings/page.tsx` (new)
- `docs/ai/worklog/2026-12-12-umar-S1-13-super-admin-account-creation-ui.md` (new)

## How to run and verify
From `frontend/`:
- `npm run lint`: passed (0 errors, 0 warnings).
- `npx next typegen`: passed (`Types generated successfully`).
- `npx tsc --noEmit`: passed (0 errors).
- `npm run build`: passed (`next build` compiled cleanly and emitted `/super-admin`, `/super-admin/audit`, `/super-admin/clinics`, `/super-admin/pharmacies`, `/super-admin/settings`).

## Decisions and assumptions
- Excluded unbacked Figma modal fields (`Registration number`, `Clinic address`, `Drug license number`, `Branch address`) so the UI strictly matches `POST /api/admin/accounts/` and the RET-29 schema.
- Since no list/analytics GET endpoint exists yet in Sprint 1, `/super-admin/clinics` and `/super-admin/pharmacies` track records created in the current browser session and `/super-admin` labels its monitoring cards as UI previews.
- Updated `LoginForm`, `DashboardRedirect`, `WorkspaceShell`, and `/dashboard/super-admin` so `super_admin` always routes to `/super-admin` instead of the old `/dashboard/super-admin` placeholder, while preserving `/dashboard/<slug>` for all other roles.

## Problems met and how they were fixed
- Installed `frontend` npm dependencies via `npm ci` so `eslint`, `tsc`, and `next build` could run locally.
- Ran `next build` with network access so `next/font/google` could fetch `Inter` during production build compilation.

## Open issues / next steps
- Wire live clinic/pharmacy list GET endpoints and audit log viewer (`ADM-06`) in Sprint 2 when those read endpoints land.
