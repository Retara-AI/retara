export type UserRole =
  | "super_admin"
  | "clinic_admin"
  | "doctor"
  | "pharmacy_user"
  | "patient";

export const ROLE_LABELS: Record<UserRole, string> = {
  super_admin: "Super Admin",
  clinic_admin: "Clinic Administrator",
  doctor: "Doctor",
  pharmacy_user: "Pharmacy User",
  patient: "Patient",
};

export function formatRoleLabel(role: UserRole): string {
  return ROLE_LABELS[role] ?? role;
}

export const ROLE_WORKSPACE_SLUGS: Record<UserRole, string> = {
  super_admin: "super-admin",
  clinic_admin: "clinic-admin",
  doctor: "doctor",
  pharmacy_user: "pharmacy",
  patient: "patient",
};

export function workspaceSlugForRole(role: UserRole): string {
  return ROLE_WORKSPACE_SLUGS[role];
}

export function roleToPath(role: UserRole): string {
  if (role === "super_admin") {
    return "/super-admin";
  }
  if (role === "clinic_admin") {
    return "/clinic-admin";
  }
  return `/dashboard/${workspaceSlugForRole(role)}`;
}

export interface WorkspaceNavItem {
  key: string;
  label: string;
}

export type SummaryStatus = "live" | "planned";

export interface WorkspaceSummaryItem {
  key: string;
  label: string;
  /** Real value from the API, or null when the card is not built yet. */
  value: string | null;
  caption: string;
  status: SummaryStatus;
}

export interface Workspace {
  slug: string;
  title: string;
  role: UserRole;
  role_label: string;
  description: string;
  navigation: WorkspaceNavItem[];
  summary: WorkspaceSummaryItem[];
}

export interface AuthUser {
  id: number | string;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  must_change_password: boolean;
}

export interface LoginRequest {
  identifier: string;
  password: string;
}

export interface RegisterRequest {
  full_name: string;
  email: string;
  password: string;
  terms_accepted: boolean;
  privacy_accepted: boolean;
}

export interface RegisterSuccess {
  message: string;
  email: string;
}

export type AuthErrorCode =
  | "invalid_credentials"
  | "email_not_verified"
  | "account_disabled"
  | "account_locked"
  | "too_many_requests"
  | "not_authenticated"
  | "password_change_required"
  | "password_change_not_required"
  | "forbidden"
  | "email_taken"
  | "username_taken"
  | "invalid_role"
  | "email_delivery_failed"
  | "consent_required"
  | "weak_password"
  | "invalid_token"
  | "token_used"
  | "expired_token"
  | "network_error"
  | "server_error"
  | "validation_error";

export interface AuthError {
  code: AuthErrorCode;
  message: string;
  status?: number;
  retryAfterSeconds?: number;
  retryable?: boolean;
}

export type LoginResult =
  | { ok: true; user: AuthUser }
  | { ok: false; error: AuthError };

export type MeResult =
  | { ok: true; user: AuthUser }
  | { ok: false; unauthenticated: true }
  | { ok: false; unauthenticated: false; error: AuthError };

export type LogoutResult =
  | { ok: true }
  | { ok: false; error: AuthError };

export type RegisterResult =
  | { ok: true; message: string; email: string }
  | { ok: false; error: AuthError };

export type VerifyEmailResult =
  | { ok: true; message: string }
  | { ok: false; error: AuthError };

export type ResendVerificationResult =
  | { ok: true; message: string }
  | { ok: false; error: AuthError };

export type WorkspaceResult =
  | { ok: true; workspace: Workspace }
  | { ok: false; unauthenticated: true }
  | { ok: false; forbidden: true }
  | { ok: false; error: AuthError };

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface ChangePasswordFieldErrors {
  current_password?: string[];
  new_password?: string[];
}

export type ChangePasswordResult =
  | { ok: true; user: AuthUser }
  | { ok: false; error: AuthError; fieldErrors?: ChangePasswordFieldErrors };

interface ApiErrorPayload {
  code?: string;
  message?: string;
  retry_after_seconds?: number;
  errors?: ChangePasswordFieldErrors;
}

interface ApiUserPayload {
  user?: Partial<AuthUser>;
}

const IS_MOCK_MODE = process.env.NEXT_PUBLIC_AUTH_MOCK === "true";
const MOCK_SESSION_COOKIE = "sessionid";
const MOCK_DELAY_MS = 450;

// Wording must match the backend so the two can never drift apart.
const RESEND_VERIFICATION_SENT_MESSAGE =
  "If an unverified account exists for that email, a new verification link is on its way. Check your inbox — the link expires in 24 hours.";
const PASSWORD_RESET_SENT_MESSAGE =
  "If an account exists for that email, a password reset link is on its way. Check your inbox — the link expires in 1 hour.";
const PASSWORD_RESET_DONE_MESSAGE =
  "Your password has been changed. You can now sign in.";

const MOCK_DEMO_USER: AuthUser = {
  id: 1,
  username: "demo",
  email: "demo@retara.health",
  full_name: "Demo User",
  role: "patient",
  must_change_password: false,
};

const MOCK_PENDING_USERS: Record<string, AuthUser> = {
  "clinic-first": {
    id: 101,
    username: "clinic-first",
    email: "clinic.first@retara.health",
    full_name: "Pending Clinic Admin",
    role: "clinic_admin",
    must_change_password: true,
  },
  "doctor-first": {
    id: 102,
    username: "doctor-first",
    email: "doctor.first@retara.health",
    full_name: "Dr. Pending Doctor",
    role: "doctor",
    must_change_password: true,
  },
  "pharmacy-first": {
    id: 103,
    username: "pharmacy-first",
    email: "pharmacy.first@retara.health",
    full_name: "Pending Pharmacy User",
    role: "pharmacy_user",
    must_change_password: true,
  },
};

function getMockUserFromCookie(cookieValue: string | null): AuthUser | null {
  if (!cookieValue) return null;
  if (cookieValue.startsWith("mock-pending:")) {
    const key = cookieValue.slice("mock-pending:".length);
    return MOCK_PENDING_USERS[key] ?? null;
  }
  if (cookieValue.startsWith("mock-changed:")) {
    const key = cookieValue.slice("mock-changed:".length);
    const base = MOCK_PENDING_USERS[key];
    return base ? { ...base, must_change_password: false } : null;
  }
  return MOCK_DEMO_USER;
}

let csrfFetchedInSession = false;

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

function getCookie(name: string): string | null {
  if (typeof document === "undefined") {
    return null;
  }
  const cookies = document.cookie ? document.cookie.split(";") : [];
  const prefix = `${encodeURIComponent(name)}=`;
  for (const rawCookie of cookies) {
    const trimmed = rawCookie.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

function setMockSessionCookie(value = "mock-session-active"): void {
  if (typeof document === "undefined") {
    return;
  }
  document.cookie = `${MOCK_SESSION_COOKIE}=${encodeURIComponent(value)}; Path=/; SameSite=Lax`;
}

function clearMockSessionCookie(): void {
  if (typeof document === "undefined") {
    return;
  }
  document.cookie = `${MOCK_SESSION_COOKIE}=; Path=/; Max-Age=0; SameSite=Lax`;
}

export function redirectToExpiredLogin(): void {
  if (typeof window !== "undefined") {
    clearMockSessionCookie();
    window.location.replace("/login?reason=expired");
  }
}

export function redirectToChangePassword(): void {
  if (typeof window !== "undefined" && window.location.pathname !== "/change-password") {
    window.location.replace("/change-password");
  }
}

function isUserRole(value: unknown): value is UserRole {
  return (
    value === "super_admin" ||
    value === "clinic_admin" ||
    value === "doctor" ||
    value === "pharmacy_user" ||
    value === "patient"
  );
}

function parseAuthUser(payload: unknown): AuthUser | null {
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const data = payload as ApiUserPayload;
  const candidate = data.user;
  if (!candidate || typeof candidate !== "object") {
    return null;
  }
  const { id, username, email, full_name, role, must_change_password } = candidate;
  if (
    (typeof id !== "string" && typeof id !== "number") ||
    typeof username !== "string" ||
    typeof email !== "string" ||
    !isUserRole(role)
  ) {
    return null;
  }
  return {
    id,
    username,
    email,
    // Older payloads may omit it; blank is the backend's own default.
    full_name: typeof full_name === "string" ? full_name : "",
    role,
    must_change_password: Boolean(must_change_password),
  };
}

async function parseJsonSafe(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function toStringArray(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) return undefined;
  const items = value.filter((item): item is string => typeof item === "string");
  return items.length > 0 ? items : undefined;
}

function extractErrorPayload(data: unknown): ApiErrorPayload {
  if (!data || typeof data !== "object") {
    return {};
  }
  const record = data as Record<string, unknown>;
  const rawErrors =
    record.errors && typeof record.errors === "object"
      ? (record.errors as Record<string, unknown>)
      : undefined;
  const rawRetryAfter =
    typeof record.retry_after_seconds === "number"
      ? record.retry_after_seconds
      : typeof record.retry_after === "number"
        ? record.retry_after
        : undefined;
  return {
    code: typeof record.code === "string" ? record.code : undefined,
    message: typeof record.message === "string" ? record.message : undefined,
    retry_after_seconds:
      rawRetryAfter !== undefined && Number.isFinite(rawRetryAfter)
        ? Math.max(0, Math.ceil(rawRetryAfter))
        : undefined,
    errors: rawErrors
      ? {
          current_password: toStringArray(rawErrors.current_password),
          new_password: toStringArray(rawErrors.new_password),
        }
      : undefined,
  };
}

/**
 * Ensures the Django csrftoken cookie is present before mutating requests.
 */
export async function ensureCsrfCookie(): Promise<string | null> {
  const existing = getCookie("csrftoken");
  if (existing && csrfFetchedInSession) {
    return existing;
  }

  const response = await fetch("/api/auth/csrf/", {
    method: "GET",
    credentials: "include",
  });

  if (response.ok) {
    csrfFetchedInSession = true;
  }

  return getCookie("csrftoken");
}

export interface ApiFetchOptions extends RequestInit {
  skipUnauthorizedRedirect?: boolean;
}

/**
 * Shared fetch wrapper for all API calls.
 * Sends session cookies, handles CSRF headers on POST/PUT/PATCH/DELETE,
 * and redirects any 401 response to /login?reason=expired unless opted out.
 */
export async function apiFetch(
  input: RequestInfo | URL,
  options: ApiFetchOptions = {}
): Promise<Response> {
  const { skipUnauthorizedRedirect = false, headers: initHeaders, ...rest } = options;
  const method = (rest.method ?? "GET").toUpperCase();
  const headers = new Headers(initHeaders);

  const isMutating =
    method === "POST" ||
    method === "PUT" ||
    method === "PATCH" ||
    method === "DELETE";

  if (isMutating) {
    const csrfToken = await ensureCsrfCookie();
    if (csrfToken && !headers.has("X-CSRFToken")) {
      headers.set("X-CSRFToken", csrfToken);
    }
    if (typeof rest.body === "string" && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
  }

  const response = await fetch(input, {
    ...rest,
    method,
    headers,
    credentials: "include",
  });

  if (response.status === 401 && !skipUnauthorizedRedirect) {
    redirectToExpiredLogin();
  }

  if (response.status === 403 && typeof window !== "undefined") {
    const cloned = response.clone();
    const payload = extractErrorPayload(await parseJsonSafe(cloned));
    if (payload.code === "password_change_required") {
      redirectToChangePassword();
    }
  }

  return response;
}

export async function login(payload: LoginRequest): Promise<LoginResult> {
  const identifier = payload.identifier.trim();
  const password = payload.password;

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);

    if (identifier === "down") {
      return {
        ok: false,
        error: {
          code: "network_error",
          message:
            "We couldn’t reach the authentication service. Check your connection and try again.",
          retryable: true,
        },
      };
    }

    if (identifier === "locked") {
      return {
        ok: false,
        error: {
          code: "account_locked",
          status: 423,
          message:
            "Too many unsuccessful sign-in attempts. For your security, sign-in is temporarily paused.",
          retryAfterSeconds: 15,
        },
      };
    }

    if (identifier === "disabled") {
      return {
        ok: false,
        error: {
          code: "account_disabled",
          status: 403,
          message:
            "This account has been disabled. Contact your clinic administrator or support for assistance.",
        },
      };
    }

    const pendingUser = MOCK_PENDING_USERS[identifier];
    if (pendingUser && password === "Temp-Pass-123") {
      setMockSessionCookie(`mock-pending:${identifier}`);
      return {
        ok: true,
        user: pendingUser,
      };
    }

    if (identifier === "demo" && password === "Password123!") {
      setMockSessionCookie();
      return {
        ok: true,
        user: MOCK_DEMO_USER,
      };
    }

    return {
      ok: false,
      error: {
        code: "invalid_credentials",
        status: 401,
        message: "The username, email, or password you entered isn’t correct.",
      },
    };
  }

  try {
    const response = await apiFetch("/api/auth/login/", {
      method: "POST",
      body: JSON.stringify({ identifier, password }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);

    if (response.ok) {
      const user = parseAuthUser(data);
      if (!user) {
        return {
          ok: false,
          error: {
            code: "server_error",
            status: response.status,
            message: "Received an unexpected response from the server. Please try again.",
            retryable: true,
          },
        };
      }
      return { ok: true, user };
    }

    const err = extractErrorPayload(data);

    if (response.status === 401) {
      return {
        ok: false,
        error: {
          code: "invalid_credentials",
          status: 401,
          message:
            err.message ??
            "The username, email, or password you entered isn’t correct.",
        },
      };
    }

    if (response.status === 403) {
      // The backend distinguishes its 403s (account_disabled,
      // email_not_verified, forbidden/CSRF). Reporting every 403 as a disabled
      // account made a plain CSRF rejection read as "Account disabled".
      const code =
        err.code === "account_disabled" ||
          err.code === "email_not_verified" ||
          err.code === "forbidden"
          ? err.code
          : "forbidden";
      return {
        ok: false,
        error: {
          code,
          status: 403,
          message:
            err.message ??
            "You do not have permission to access this resource.",
        },
      };
    }

    if (response.status === 423) {
      return {
        ok: false,
        error: {
          code: "account_locked",
          status: 423,
          message:
            err.message ??
            "Too many unsuccessful sign-in attempts. For your security, sign-in is temporarily paused.",
          retryAfterSeconds: err.retry_after_seconds ?? 60,
        },
      };
    }

    if (response.status === 429) {
      return {
        ok: false,
        error: {
          code: "too_many_requests",
          status: 429,
          message:
            err.message ??
            "Too many requests right now. Please wait a moment and try again.",
          retryable: true,
        },
      };
    }

    return {
      ok: false,
      error: {
        code: "server_error",
        status: response.status,
        message:
          err.message ??
          "Something went wrong on our end while signing you in. Please try again.",
        retryable: true,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn’t reach the authentication service. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}

export async function getMe(options?: {
  redirectOn401?: boolean;
}): Promise<MeResult> {
  const redirectOn401 = options?.redirectOn401 ?? false;

  if (IS_MOCK_MODE) {
    await wait(260);
    const cookieVal = getCookie(MOCK_SESSION_COOKIE);
    const mockUser = getMockUserFromCookie(cookieVal);
    if (mockUser) {
      return { ok: true, user: mockUser };
    }
    if (redirectOn401) {
      redirectToExpiredLogin();
    }
    return { ok: false, unauthenticated: true };
  }

  try {
    const response = await apiFetch("/api/auth/me/", {
      method: "GET",
      skipUnauthorizedRedirect: !redirectOn401,
    });

    if (response.status === 401) {
      return { ok: false, unauthenticated: true };
    }

    const data = await parseJsonSafe(response);
    if (response.ok) {
      const user = parseAuthUser(data);
      if (user) {
        return { ok: true, user };
      }
    }

    return {
      ok: false,
      unauthenticated: false,
      error: {
        code: "server_error",
        status: response.status,
        message: "Unable to verify your current session.",
        retryable: true,
      },
    };
  } catch {
    return {
      ok: false,
      unauthenticated: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to verify your session.",
        retryable: true,
      },
    };
  }
}

export async function logout(): Promise<LogoutResult> {
  if (IS_MOCK_MODE) {
    await wait(220);
    clearMockSessionCookie();
    return { ok: true };
  }

  try {
    const response = await apiFetch("/api/auth/logout/", {
      method: "POST",
      skipUnauthorizedRedirect: true,
    });

    if (response.ok || response.status === 204 || response.status === 401) {
      return { ok: true };
    }

    return {
      ok: false,
      error: {
        code: "server_error",
        status: response.status,
        message: "Could not complete sign-out. Please try again.",
        retryable: true,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Network error while signing out. Please try again.",
        retryable: true,
      },
    };
  }
}

export async function registerAccount(
  payload: RegisterRequest
): Promise<RegisterResult> {
  const fullName = payload.full_name.trim();
  const email = payload.email.trim();
  const password = payload.password;

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);
    if (email.toLowerCase() === "down@example.com") {
      return {
        ok: false,
        error: {
          code: "network_error",
          message:
            "We couldn’t reach the registration service. Check your connection and try again.",
          retryable: true,
        },
      };
    }

    return {
      ok: true,
      message:
        "Account created. Check your inbox for the link to verify your email.",
      email,
    };
  }

  try {
    const response = await apiFetch("/api/auth/register/", {
      method: "POST",
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
        terms_accepted: payload.terms_accepted,
        privacy_accepted: payload.privacy_accepted,
      }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);
    if (response.ok) {
      return {
        ok: true,
        message:
          "Account created. Check your inbox for the link to verify your email.",
        email,
      };
    }

    const err = extractErrorPayload(data);
    const knownCodes: AuthErrorCode[] = [
      "email_taken",
      "consent_required",
      "weak_password",
      "validation_error",
    ];
    const code =
      err.code && knownCodes.includes(err.code as AuthErrorCode)
        ? (err.code as AuthErrorCode)
        : response.status === 400
          ? "validation_error"
          : "server_error";

    return {
      ok: false,
      error: {
        code,
        status: response.status,
        message:
          err.message ??
          "We couldn’t create your account right now. Please review your details and try again.",
        retryable: response.status >= 500,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn’t reach the registration service. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}

export async function verifyEmail(token: string): Promise<VerifyEmailResult> {
  const trimmedToken = token.trim();

  if (!trimmedToken) {
    return {
      ok: false,
      error: {
        code: "invalid_token",
        status: 400,
        message: "This verification link is invalid or incomplete.",
      },
    };
  }

  if (IS_MOCK_MODE) {
    await wait(300);
    return {
      ok: true,
      message: "Your email is verified. You can now sign in.",
    };
  }

  try {
    const response = await apiFetch(
      `/api/auth/verify-email/?token=${encodeURIComponent(trimmedToken)}`,
      { method: "GET", skipUnauthorizedRedirect: true }
    );

    const data = await parseJsonSafe(response);
    if (response.ok) {
      return {
        ok: true,
        message: "Your email is verified. You can now sign in.",
      };
    }

    const err = extractErrorPayload(data);
    const knownCodes: AuthErrorCode[] = [
      "invalid_token",
      "token_used",
      "expired_token",
    ];
    return {
      ok: false,
      error: {
        code:
          err.code && knownCodes.includes(err.code as AuthErrorCode)
            ? (err.code as AuthErrorCode)
            : "server_error",
        status: response.status,
        message:
          err.message ??
          "We couldn’t verify this link. Please try again or contact support.",
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn’t reach the verification service. Check your connection and try again.",
      },
    };
  }
}

function parseRetryAfterHeader(headerValue: string | null): number | undefined {
  if (!headerValue) return undefined;
  const numeric = Number(headerValue.trim());
  if (Number.isFinite(numeric) && numeric >= 0) {
    return Math.ceil(numeric);
  }
  return undefined;
}

/**
 * Requests a fresh email-verification link. The backend response is identical
 * for unknown, already-verified, and unverified addresses.
 */
export async function resendVerificationEmail(
  email: string
): Promise<ResendVerificationResult> {
  const trimmedEmail = email.trim();

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);
    return { ok: true, message: RESEND_VERIFICATION_SENT_MESSAGE };
  }

  try {
    const response = await apiFetch("/api/auth/verify-email/resend/", {
      method: "POST",
      body: JSON.stringify({ email: trimmedEmail }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);
    if (response.ok) {
      const payload = data as { message?: string } | null;
      return {
        ok: true,
        message: payload?.message ?? RESEND_VERIFICATION_SENT_MESSAGE,
      };
    }

    const err = extractErrorPayload(data);
    const retryAfterSeconds =
      err.retry_after_seconds ??
      parseRetryAfterHeader(response.headers.get("Retry-After"));

    if (response.status === 429 || err.code === "too_many_requests") {
      return {
        ok: false,
        error: {
          code: "too_many_requests",
          status: 429,
          retryAfterSeconds,
          message:
            err.message ??
            "Too many requests. Please wait a moment before trying again.",
          retryable: false,
        },
      };
    }

    if (response.status === 503 || err.code === "email_delivery_failed") {
      return {
        ok: false,
        error: {
          code: "email_delivery_failed",
          status: response.status,
          message:
            err.message ??
            "Could not deliver verification email. Please try again later.",
          retryable: true,
        },
      };
    }

    return {
      ok: false,
      error: {
        code: err.code === "validation_error" ? "validation_error" : "server_error",
        status: response.status,
        message:
          err.message ??
          "We couldn’t resend the verification email right now. Please try again.",
        retryable: response.status >= 500,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn’t reach the verification service. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}

export type PasswordResetRequestResult =
  | { ok: true; message: string }
  | { ok: false; error: AuthError };

export type PasswordResetConfirmResult =
  | { ok: true; message: string }
  | { ok: false; error: AuthError };

/**
 * Asks the backend to email a single-use reset link. The response is
 * deliberately identical for known and unknown addresses, so the UI must not
 * claim the account exists.
 */
export async function requestPasswordReset(
  email: string
): Promise<PasswordResetRequestResult> {
  const trimmedEmail = email.trim();

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);
    return { ok: true, message: PASSWORD_RESET_SENT_MESSAGE };
  }

  try {
    const response = await apiFetch("/api/auth/password-reset/", {
      method: "POST",
      body: JSON.stringify({ email: trimmedEmail }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);
    if (response.ok) {
      const payload = data as { message?: string } | null;
      return { ok: true, message: payload?.message ?? PASSWORD_RESET_SENT_MESSAGE };
    }

    const err = extractErrorPayload(data);

    if (response.status === 429) {
      return {
        ok: false,
        error: {
          code: "too_many_requests",
          status: 429,
          message:
            err.message ??
            "Too many password reset requests right now. Please wait a moment and try again.",
          retryable: true,
        },
      };
    }

    return {
      ok: false,
      error: {
        code: err.code === "validation_error" ? "validation_error" : "server_error",
        status: response.status,
        message:
          err.message ??
          "We couldn't start the password reset right now. Please try again.",
        retryable: response.status >= 500,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn't reach the authentication service. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}

/** Swaps the emailed token for a new password. */
export async function confirmPasswordReset(
  token: string,
  password: string
): Promise<PasswordResetConfirmResult> {
  const trimmedToken = token.trim();

  if (!trimmedToken) {
    return {
      ok: false,
      error: {
        code: "invalid_token",
        status: 400,
        message: "This password reset link is invalid or incomplete.",
      },
    };
  }

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);
    return { ok: true, message: PASSWORD_RESET_DONE_MESSAGE };
  }

  try {
    const response = await apiFetch("/api/auth/password-reset/confirm/", {
      method: "POST",
      body: JSON.stringify({ token: trimmedToken, password }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);
    if (response.ok) {
      return { ok: true, message: PASSWORD_RESET_DONE_MESSAGE };
    }

    const err = extractErrorPayload(data);
    const knownCodes: AuthErrorCode[] = [
      "invalid_token",
      "token_used",
      "expired_token",
      "weak_password",
      "validation_error",
    ];

    if (response.status === 429) {
      return {
        ok: false,
        error: {
          code: "too_many_requests",
          status: 429,
          message:
            err.message ??
            "Too many password reset attempts. Please wait a moment and try again.",
          retryable: true,
        },
      };
    }

    const code =
      err.code && knownCodes.includes(err.code as AuthErrorCode)
        ? (err.code as AuthErrorCode)
        : response.status === 400
          ? "validation_error"
          : "server_error";

    let message =
      err.message ?? "We couldn't reset your password. Please try again.";
    if (code === "invalid_token") {
      message =
        err.message ??
        "This password reset link is invalid or incomplete. Request a new one to continue.";
    } else if (code === "expired_token") {
      message =
        err.message ??
        "This password reset link has expired. Reset links are valid for 1 hour. Request a new one to continue.";
    } else if (code === "token_used") {
      message =
        err.message ??
        "This password reset link has already been used. Request a new one if you still need to reset your password.";
    }

    return {
      ok: false,
      error: {
        code,
        status: response.status,
        message,
        retryable: response.status >= 500,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn't reach the authentication service. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}

export async function getWorkspace(slug: string): Promise<WorkspaceResult> {
  if (IS_MOCK_MODE) {
    await wait(260);
    const hasSession = Boolean(getCookie(MOCK_SESSION_COOKIE));
    if (!hasSession) {
      return { ok: false, unauthenticated: true };
    }
    return {
      ok: true,
      workspace: {
        slug,
        title: "Demo workspace",
        role: MOCK_DEMO_USER.role,
        role_label: formatRoleLabel(MOCK_DEMO_USER.role),
        description: "Preview data for local development.",
        navigation: [{ key: "dashboard", label: "Dashboard" }],
        summary: [
          {
            key: "preview",
            label: "Preview",
            value: null,
            caption: "Mock mode has no backing data",
            status: "planned",
          },
        ],
      },
    };
  }

  try {
    const response = await apiFetch(`/api/workspaces/${slug}/`, {
      method: "GET",
      skipUnauthorizedRedirect: true,
    });

    if (response.status === 401) {
      return { ok: false, unauthenticated: true };
    }

    if (response.status === 403) {
      return { ok: false, forbidden: true };
    }

    const data = await parseJsonSafe(response);
    if (response.ok) {
      const workspace = (data as { workspace?: Workspace } | null)?.workspace;
      if (workspace && typeof workspace.slug === "string") {
        return { ok: true, workspace };
      }
    }

    const err = extractErrorPayload(data);
    return {
      ok: false,
      error: {
        code: "server_error",
        status: response.status,
        message:
          err.message ?? "Unable to load this workspace. Please try again.",
        retryable: true,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to load this workspace.",
        retryable: true,
      },
    };
  }
}

export type OrganizationType = "clinic" | "pharmacy";
export type AdminCreatedRole = "clinic_admin" | "pharmacy_user";

export interface AdminCreatedOrganization {
  type: OrganizationType;
  id: number;
  name: string;
  is_active: boolean;
}

export interface CreateSuperAdminAccountRequest {
  email: string;
  username: string;
  role: AdminCreatedRole;
  full_name?: string;
  name?: string;
}

export type CreateSuperAdminAccountResult =
  | {
    ok: true;
    message: string;
    user: AuthUser;
    organization: AdminCreatedOrganization;
  }
  | { ok: false; unauthenticated?: true; forbidden?: true; error: AuthError };

export async function createSuperAdminAccount(
  payload: CreateSuperAdminAccountRequest
): Promise<CreateSuperAdminAccountResult> {
  const email = payload.email.trim().toLowerCase();
  const username = payload.username.trim();
  const fullName = (payload.full_name ?? "").trim();
  const name = (payload.name ?? "").trim();

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);
    const orgType: OrganizationType =
      payload.role === "clinic_admin" ? "clinic" : "pharmacy";
    return {
      ok: true,
      message: "Account created and initial credentials emailed.",
      user: {
        id: Date.now(),
        username,
        email,
        full_name: fullName,
        role: payload.role,
        must_change_password: true,
      },
      organization: {
        type: orgType,
        id: Math.floor(1000 + Math.random() * 9000),
        name,
        is_active: true,
      },
    };
  }

  try {
    const response = await apiFetch("/api/admin/accounts/", {
      method: "POST",
      body: JSON.stringify({
        email,
        username,
        role: payload.role,
        full_name: fullName,
        name,
      }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);
    if (response.status === 201 || response.ok) {
      const record = data as {
        message?: string;
        user?: Partial<AuthUser>;
        organization?: Partial<AdminCreatedOrganization>;
      } | null;
      const user = parseAuthUser(record);
      const org = record?.organization;
      if (
        user &&
        org &&
        (org.type === "clinic" || org.type === "pharmacy") &&
        typeof org.id === "number"
      ) {
        return {
          ok: true,
          message:
            record?.message ??
            "Account created and initial credentials emailed.",
          user,
          organization: {
            type: org.type,
            id: org.id,
            name: typeof org.name === "string" ? org.name : "",
            is_active: Boolean(org.is_active ?? true),
          },
        };
      }
    }

    const err = extractErrorPayload(data);
    if (response.status === 401) {
      return {
        ok: false,
        unauthenticated: true,
        error: {
          code: "not_authenticated",
          status: 401,
          message:
            err.message ?? "Your session has expired. Please sign in again.",
        },
      };
    }

    if (response.status === 403) {
      return {
        ok: false,
        forbidden: true,
        error: {
          code: "forbidden",
          status: 403,
          message:
            err.message ??
            "You do not have permission to create organization accounts.",
        },
      };
    }

    const knownCodes: AuthErrorCode[] = [
      "email_taken",
      "username_taken",
      "invalid_role",
      "validation_error",
      "email_delivery_failed",
    ];
    const code =
      err.code && knownCodes.includes(err.code as AuthErrorCode)
        ? (err.code as AuthErrorCode)
        : response.status === 400
          ? "validation_error"
          : "server_error";

    return {
      ok: false,
      error: {
        code,
        status: response.status,
        message:
          err.message ??
          "We couldn't create the account right now. Please review the fields and try again.",
        retryable: response.status >= 500,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn't reach the server. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}


export interface PasswordPolicy {
  min_length: number;
}

export async function getPasswordPolicy(): Promise<PasswordPolicy | null> {
  if (IS_MOCK_MODE) {
    return null;
  }
  try {
    const response = await apiFetch("/api/auth/password-policy/", {
      method: "GET",
      skipUnauthorizedRedirect: true,
    });
    if (!response.ok) {
      return null;
    }
    const data = (await parseJsonSafe(response)) as { min_length?: unknown } | null;
    if (data && typeof data.min_length === "number" && data.min_length > 0) {
      return { min_length: data.min_length };
    }
    return null;
  } catch {
    return null;
  }
}

export async function changePassword(
  payload: ChangePasswordRequest
): Promise<ChangePasswordResult> {
  const currentPassword = payload.current_password;
  const newPassword = payload.new_password;

  if (IS_MOCK_MODE) {
    await wait(MOCK_DELAY_MS);
    const cookieVal = getCookie(MOCK_SESSION_COOKIE);
    const currentUser = getMockUserFromCookie(cookieVal);

    if (!currentUser) {
      redirectToExpiredLogin();
      return {
        ok: false,
        error: {
          code: "not_authenticated",
          status: 401,
          message: "Your session has expired. Please sign in again.",
        },
      };
    }

    if (!currentUser.must_change_password) {
      return {
        ok: false,
        error: {
          code: "password_change_not_required",
          status: 403,
          message: "A password change is not required for this account.",
        },
      };
    }

    if (currentPassword !== "Temp-Pass-123") {
      const msg = "Your temporary password is incorrect.";
      return {
        ok: false,
        error: { code: "validation_error", status: 400, message: msg },
        fieldErrors: { current_password: [msg] },
      };
    }

    const errors: string[] = [];
    if (/^\d+$/.test(newPassword)) {
      errors.push("This password is entirely numeric.");
    }
    if (newPassword === currentPassword) {
      errors.push("Your new password must differ from your temporary password.");
    }
    if (["password123", "1234567890", "qwerty12345"].includes(newPassword.toLowerCase())) {
      errors.push("This password is too common.");
    }
    if (
      newPassword.toLowerCase().includes(currentUser.username.toLowerCase()) ||
      newPassword.toLowerCase().includes(currentUser.email.split("@")[0].toLowerCase())
    ) {
      errors.push("The password is too similar to the username.");
    }

    if (errors.length > 0) {
      return {
        ok: false,
        error: { code: "validation_error", status: 400, message: errors[0] },
        fieldErrors: { new_password: errors },
      };
    }

    if (cookieVal && cookieVal.startsWith("mock-pending:")) {
      const key = cookieVal.slice("mock-pending:".length);
      setMockSessionCookie(`mock-changed:${key}`);
    }
    return {
      ok: true,
      user: { ...currentUser, must_change_password: false },
    };
  }

  try {
    const response = await apiFetch("/api/auth/change-password/", {
      method: "POST",
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    });

    const data = await parseJsonSafe(response);
    if (response.ok) {
      const user = parseAuthUser(data);
      if (user) {
        return { ok: true, user };
      }
      return {
        ok: false,
        error: {
          code: "server_error",
          status: response.status,
          message: "Received an unexpected response from the server. Please try again.",
          retryable: true,
        },
      };
    }

    const err = extractErrorPayload(data);

    if (response.status === 401) {
      return {
        ok: false,
        error: {
          code: "not_authenticated",
          status: 401,
          message: err.message ?? "Your session has expired. Please sign in again.",
        },
      };
    }

    if (response.status === 403) {
      return {
        ok: false,
        error: {
          code:
            err.code === "password_change_not_required"
              ? "password_change_not_required"
              : "forbidden",
          status: 403,
          message: err.message ?? "Password change is not allowed right now.",
        },
      };
    }

    if (response.status === 429) {
      return {
        ok: false,
        error: {
          code: "too_many_requests",
          status: 429,
          message:
            err.message ??
            "Too many password change attempts. Please wait and try again.",
          retryable: true,
        },
      };
    }

    if (response.status === 400) {
      return {
        ok: false,
        error: {
          code: "validation_error",
          status: 400,
          message: err.message ?? "Please review the highlighted fields.",
        },
        fieldErrors: err.errors,
      };
    }

    return {
      ok: false,
      error: {
        code: "server_error",
        status: response.status,
        message:
          err.message ??
          "Something went wrong while updating your password. Please try again.",
        retryable: true,
      },
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn’t reach the authentication service. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}
