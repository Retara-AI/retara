import type { Metadata } from "next";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { AuthShell } from "@/components/auth/AuthShell";
import { ChangePasswordForm } from "@/components/auth/ChangePasswordForm";
import { roleToPath, type AuthUser, type UserRole } from "@/lib/api/auth";

export const metadata: Metadata = {
  title: "Create your password",
  description: "Set a new password before accessing your Retara workspace.",
};

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";
const IS_MOCK_MODE = process.env.NEXT_PUBLIC_AUTH_MOCK === "true";

function isValidRole(value: unknown): value is UserRole {
  return (
    value === "super_admin" ||
    value === "clinic_admin" ||
    value === "doctor" ||
    value === "pharmacy_user" ||
    value === "patient"
  );
}

function parseServerUser(payload: unknown): AuthUser | null {
  if (!payload || typeof payload !== "object") return null;
  const candidate = (payload as { user?: Partial<AuthUser> }).user;
  if (!candidate || typeof candidate !== "object") return null;
  if (
    (typeof candidate.id !== "string" && typeof candidate.id !== "number") ||
    typeof candidate.username !== "string" ||
    typeof candidate.email !== "string" ||
    !isValidRole(candidate.role)
  ) {
    return null;
  }
  return {
    id: candidate.id,
    username: candidate.username,
    email: candidate.email,
    full_name: typeof candidate.full_name === "string" ? candidate.full_name : "",
    role: candidate.role,
    must_change_password: Boolean(candidate.must_change_password),
  };
}

async function resolveSessionUser(): Promise<AuthUser | null> {
  const cookieStore = await cookies();
  const sessionCookie = cookieStore.get("sessionid")?.value;
  if (!sessionCookie) {
    return null;
  }

  if (IS_MOCK_MODE) {
    const decoded = decodeURIComponent(sessionCookie);
    if (decoded === "mock-pending:clinic-first") {
      return {
        id: 101,
        username: "clinic-first",
        email: "clinic.first@retara.health",
        full_name: "Pending Clinic Admin",
        role: "clinic_admin",
        must_change_password: true,
      };
    }
    if (decoded === "mock-pending:doctor-first") {
      return {
        id: 102,
        username: "doctor-first",
        email: "doctor.first@retara.health",
        full_name: "Dr. Pending Doctor",
        role: "doctor",
        must_change_password: true,
      };
    }
    if (decoded === "mock-pending:pharmacy-first") {
      return {
        id: 103,
        username: "pharmacy-first",
        email: "pharmacy.first@retara.health",
        full_name: "Pending Pharmacy User",
        role: "pharmacy_user",
        must_change_password: true,
      };
    }
    return {
      id: 1,
      username: "demo",
      email: "demo@retara.health",
      full_name: "Demo User",
      role: "patient",
      must_change_password: false,
    };
  }

  try {
    const response = await fetch(`${BACKEND_URL}/api/auth/me/`, {
      method: "GET",
      headers: {
        Cookie: cookieStore.toString(),
      },
      cache: "no-store",
    });
    if (!response.ok) {
      return null;
    }
    const payload = (await response.json()) as unknown;
    return parseServerUser(payload);
  } catch {
    return null;
  }
}

async function fetchPasswordMinLength(): Promise<number | null> {
  if (IS_MOCK_MODE) {
    return null;
  }
  try {
    const response = await fetch(`${BACKEND_URL}/api/auth/password-policy/`, {
      method: "GET",
      cache: "no-store",
    });
    if (!response.ok) {
      return null;
    }
    const data = (await response.json()) as { min_length?: unknown };
    return typeof data.min_length === "number" && data.min_length > 0
      ? data.min_length
      : null;
  } catch {
    return null;
  }
}

export default async function ChangePasswordPage() {
  const user = await resolveSessionUser();

  if (!user) {
    redirect("/login");
  }

  if (!user.must_change_password) {
    redirect(roleToPath(user.role));
  }

  const minLength = await fetchPasswordMinLength();

  return (
    <AuthShell>
      <ChangePasswordForm user={user} initialMinLength={minLength} />
    </AuthShell>
  );
}
