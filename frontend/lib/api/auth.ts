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

export interface AuthUser {
  id: number | string;
  username: string;
  email: string;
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
}

export type AuthErrorCode =
  | "invalid_credentials"
  | "account_disabled"
  | "account_locked"
  | "too_many_requests"
  | "not_authenticated"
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
  | { ok: true; message: string }
  | { ok: false; error: AuthError };

interface ApiErrorPayload {
  code?: string;
  message?: string;
  retry_after_seconds?: number;
}

interface ApiUserPayload {
  user?: Partial<AuthUser>;
}

const IS_MOCK_MODE = process.env.NEXT_PUBLIC_AUTH_MOCK === "true";
const MOCK_SESSION_COOKIE = "sessionid";
const MOCK_DELAY_MS = 450;

const MOCK_DEMO_USER: AuthUser = {
  id: 1,
  username: "demo",
  email: "demo@retara.health",
  role: "patient",
  must_change_password: false,
};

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

function setMockSessionCookie(): void {
  if (typeof document === "undefined") {
    return;
  }
  document.cookie = `${MOCK_SESSION_COOKIE}=mock-session-active; Path=/; SameSite=Lax`;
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
  const { id, username, email, role, must_change_password } = candidate;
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

function extractErrorPayload(data: unknown): ApiErrorPayload {
  if (!data || typeof data !== "object") {
    return {};
  }
  const record = data as Record<string, unknown>;
  return {
    code: typeof record.code === "string" ? record.code : undefined,
    message: typeof record.message === "string" ? record.message : undefined,
    retry_after_seconds:
      typeof record.retry_after_seconds === "number" &&
      Number.isFinite(record.retry_after_seconds)
        ? Math.max(0, Math.ceil(record.retry_after_seconds))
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
      return {
        ok: false,
        error: {
          code: "account_disabled",
          status: 403,
          message:
            err.message ??
            "This account has been disabled. Contact your clinic administrator or support for assistance.",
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
    const hasSession = Boolean(getCookie(MOCK_SESSION_COOKIE));
    if (hasSession) {
      return { ok: true, user: MOCK_DEMO_USER };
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
      message: "Your account is ready. Sign in to begin your screening.",
    };
  }

  try {
    const response = await apiFetch("/api/auth/register/", {
      method: "POST",
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
      }),
      skipUnauthorizedRedirect: true,
    });

    const data = await parseJsonSafe(response);
    if (response.ok) {
      return {
        ok: true,
        message: "Your account has been created. Please sign in to continue.",
      };
    }

    const err = extractErrorPayload(data);
    return {
      ok: false,
      error: {
        code: response.status === 400 ? "validation_error" : "server_error",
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
