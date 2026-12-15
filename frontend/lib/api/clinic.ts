import { apiFetch, type AuthUser } from "@/lib/api/auth";
import type { DoctorAvailabilitySlot } from "@/lib/api/doctors";

export interface ClinicInfo {
  id: number;
  name: string;
  city: string;
  is_active: boolean;
}

export interface ClinicDoctorsSummary {
  total_doctors: number;
  active_accounts: number;
  pending_password_change: number;
  inactive_accounts: number;
  specialties_count: number;
  specialties: string[];
}

export interface ClinicDoctorRecord {
  id: number;
  user_id: number;
  username: string;
  email: string;
  full_name: string;
  clinic_id: number;
  clinic_name: string;
  specialty: string;
  license_number: string;
  availability: DoctorAvailabilitySlot[];
  is_active: boolean;
  user_is_active: boolean;
  must_change_password: boolean;
  created_at: string;
  updated_at: string;
}

export type ClinicDoctorStatusFilter =
  | ""
  | "active"
  | "pending_password_change"
  | "inactive";

export interface ClinicDoctorsQuery {
  q?: string;
  specialty?: string;
  status?: ClinicDoctorStatusFilter;
  page?: number;
}

export interface CreateClinicDoctorInput {
  full_name: string;
  email: string;
  username: string;
  specialty?: string;
  license_number?: string;
  city?: string;
  consultation_fee?: string | null;
  experience_years?: number | null;
  bio?: string;
}

export type ClinicApiErrorCode =
  | "validation_error"
  | "email_taken"
  | "username_taken"
  | "clinic_not_found"
  | "not_authenticated"
  | "forbidden"
  | "email_delivery_failed"
  | "network_error"
  | "server_error";

export interface ClinicApiError {
  code: ClinicApiErrorCode;
  message: string;
  status?: number;
  fields?: Record<string, string>;
  retryable?: boolean;
}

export type ClinicDoctorsListResult =
  | {
      ok: true;
      clinic: ClinicInfo;
      summary: ClinicDoctorsSummary;
      count: number;
      next: string | null;
      previous: string | null;
      results: ClinicDoctorRecord[];
    }
  | {
      ok: false;
      unauthenticated?: true;
      forbidden?: true;
      error: ClinicApiError;
    };

export type CreateClinicDoctorResult =
  | {
      ok: true;
      message: string;
      user: AuthUser;
      doctor: ClinicDoctorRecord;
    }
  | {
      ok: false;
      unauthenticated?: true;
      forbidden?: true;
      error: ClinicApiError;
    };

async function parseJsonSafe(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function parseFieldErrors(rawFields: unknown): Record<string, string> | undefined {
  if (!rawFields || typeof rawFields !== "object") {
    return undefined;
  }
  const parsed: Record<string, string> = {};
  for (const [key, value] of Object.entries(rawFields as Record<string, unknown>)) {
    if (Array.isArray(value) && typeof value[0] === "string") {
      parsed[key] = value[0];
    } else if (typeof value === "string") {
      parsed[key] = value;
    }
  }
  return Object.keys(parsed).length > 0 ? parsed : undefined;
}

function extractClinicError(
  data: unknown,
  status: number,
  fallbackMessage: string
): ClinicApiError {
  const record =
    data && typeof data === "object"
      ? (data as Record<string, unknown>)
      : {};
  const rawCode = typeof record.code === "string" ? record.code : "";
  const message =
    typeof record.message === "string" ? record.message : fallbackMessage;

  const knownCodes: ClinicApiErrorCode[] = [
    "validation_error",
    "email_taken",
    "username_taken",
    "clinic_not_found",
    "not_authenticated",
    "forbidden",
    "email_delivery_failed",
  ];

  const code: ClinicApiErrorCode = knownCodes.includes(rawCode as ClinicApiErrorCode)
    ? (rawCode as ClinicApiErrorCode)
    : status === 400
      ? "validation_error"
      : status === 401
        ? "not_authenticated"
        : status === 403
          ? "forbidden"
          : "server_error";

  return {
    code,
    message,
    status,
    fields: parseFieldErrors(record.fields),
    retryable: status >= 500,
  };
}

export async function listClinicDoctors(
  query: ClinicDoctorsQuery = {}
): Promise<ClinicDoctorsListResult> {
  const params = new URLSearchParams();
  if (query.q && query.q.trim()) {
    params.set("q", query.q.trim());
  }
  if (query.specialty && query.specialty.trim()) {
    params.set("specialty", query.specialty.trim());
  }
  if (query.status) {
    params.set("status", query.status);
  }
  if (query.page && query.page > 1) {
    params.set("page", String(query.page));
  }

  const queryString = params.toString();
  const url = queryString
    ? `/api/clinic/doctors/?${queryString}`
    : "/api/clinic/doctors/";

  try {
    const response = await apiFetch(url, {
      method: "GET",
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);

    if (response.status === 401) {
      return {
        ok: false,
        unauthenticated: true,
        error: extractClinicError(
          data,
          401,
          "Your session has expired. Please sign in again."
        ),
      };
    }

    if (response.status === 403) {
      return {
        ok: false,
        forbidden: true,
        error: extractClinicError(
          data,
          403,
          "You do not have permission to view this clinic's doctor roster."
        ),
      };
    }

    if (response.ok && data && typeof data === "object") {
      const payload = data as {
        clinic?: ClinicInfo;
        summary?: ClinicDoctorsSummary;
        count?: number;
        next?: string | null;
        previous?: string | null;
        results?: ClinicDoctorRecord[];
      };

      if (
        payload.clinic &&
        typeof payload.clinic.id === "number" &&
        payload.summary &&
        Array.isArray(payload.results)
      ) {
        return {
          ok: true,
          clinic: payload.clinic,
          summary: payload.summary,
          count: typeof payload.count === "number" ? payload.count : payload.results.length,
          next: payload.next ?? null,
          previous: payload.previous ?? null,
          results: payload.results,
        };
      }
    }

    return {
      ok: false,
      error: extractClinicError(
        data,
        response.status,
        "Unable to load your clinic doctor roster right now."
      ),
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to load the doctor roster.",
        retryable: true,
      },
    };
  }
}

export async function createClinicDoctor(
  payload: CreateClinicDoctorInput
): Promise<CreateClinicDoctorResult> {
  const body: Record<string, unknown> = {
    full_name: payload.full_name.trim(),
    email: payload.email.trim().toLowerCase(),
    username: payload.username.trim(),
  };

  if (payload.specialty !== undefined && payload.specialty.trim()) {
    body.specialty = payload.specialty.trim();
  }
  if (payload.license_number !== undefined && payload.license_number.trim()) {
    body.license_number = payload.license_number.trim();
  }

  try {
    const response = await apiFetch("/api/clinic/doctors/", {
      method: "POST",
      body: JSON.stringify(body),
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);

    if (response.status === 201 || response.ok) {
      const record = data as {
        message?: string;
        user?: AuthUser;
        doctor?: Partial<ClinicDoctorRecord>;
      } | null;
      if (record?.user && record?.doctor && typeof record.doctor.id === "number") {
        return {
          ok: true,
          message:
            record.message ??
            "Doctor account created and initial credentials emailed.",
          user: record.user,
          doctor: {
            id: record.doctor.id,
            user_id: Number(record.doctor.user_id ?? record.user.id),
            username: record.doctor.username ?? record.user.username,
            email: record.doctor.email ?? record.user.email,
            full_name: record.doctor.full_name ?? record.user.full_name,
            clinic_id: Number(record.doctor.clinic_id ?? 0),
            clinic_name: record.doctor.clinic_name ?? "",
            specialty: record.doctor.specialty ?? "",
            license_number: record.doctor.license_number ?? "",
            availability: Array.isArray(record.doctor.availability)
              ? record.doctor.availability
              : [],
            is_active: Boolean(record.doctor.is_active ?? true),
            user_is_active: true,
            must_change_password: Boolean(record.user.must_change_password),
            created_at: record.doctor.created_at ?? "",
            updated_at: record.doctor.updated_at ?? "",
          },
        };
      }
    }

    if (response.status === 401) {
      return {
        ok: false,
        unauthenticated: true,
        error: extractClinicError(
          data,
          401,
          "Your session has expired. Please sign in again."
        ),
      };
    }

    if (response.status === 403) {
      return {
        ok: false,
        forbidden: true,
        error: extractClinicError(
          data,
          403,
          "You do not have permission to onboard doctors for this clinic."
        ),
      };
    }

    return {
      ok: false,
      error: extractClinicError(
        data,
        response.status,
        "We could not create the doctor account. Please review the form and try again."
      ),
    };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "We could not reach the server. Check your connection and try again.",
        retryable: true,
      },
    };
  }
}
