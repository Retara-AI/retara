import { apiFetch } from "@/lib/api/auth";

export interface PublicDoctorAvailabilitySlot {
  id?: number;
  slot_start: string;
  slot_end: string;
}

export interface PublicDoctor {
  id: number;
  full_name: string;
  clinic_id: number;
  clinic_name: string;
  specialty: string;
  city: string;
  consultation_fee: string | null;
  fee: string | null;
  experience_years: number | null;
  bio: string;
  availability: PublicDoctorAvailabilitySlot[];
  is_active: boolean;
}

export interface PublicClinic {
  id: number;
  name: string;
  city: string;
  address: string;
  phone: string;
  contact_email: string;
  description: string;
  specialties: string[];
  doctor_count: number;
  is_active: boolean;
}

export interface PaginatedDirectoryResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface DirectorySearchParams {
  q?: string;
  name?: string;
  city?: string;
  specialty?: string;
  page?: number;
}

export interface DirectorySearchError {
  code: string;
  message: string;
  status?: number;
}

export type DirectorySearchResult<T> =
  | { ok: true; data: PaginatedDirectoryResponse<T> }
  | {
      ok: false;
      aborted?: true;
      unauthenticated?: true;
      invalidPage?: true;
      error: DirectorySearchError;
    };

export const DIRECTORY_PAGE_SIZE = 10;

export function buildDirectoryQueryString(params: DirectorySearchParams): string {
  const search = new URLSearchParams();
  const q = params.q?.trim();
  const name = params.name?.trim();
  const city = params.city?.trim();
  const specialty = params.specialty?.trim();

  if (q) search.set("q", q);
  if (name) search.set("name", name);
  if (city) search.set("city", city);
  if (specialty) search.set("specialty", specialty);
  if (typeof params.page === "number" && Number.isInteger(params.page) && params.page > 0) {
    search.set("page", String(params.page));
  }

  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

async function parseJsonSafe(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function extractMessage(data: unknown, fallback: string): { code: string; message: string } {
  if (data && typeof data === "object") {
    const record = data as Record<string, unknown>;
    const code = typeof record.code === "string" ? record.code : "server_error";
    const message =
      typeof record.message === "string"
        ? record.message
        : typeof record.detail === "string"
          ? record.detail
          : fallback;
    return { code, message };
  }
  return { code: "server_error", message: fallback };
}

function isPaginatedPayload<T>(data: unknown): data is PaginatedDirectoryResponse<T> {
  if (!data || typeof data !== "object") return false;
  const record = data as Record<string, unknown>;
  return (
    typeof record.count === "number" &&
    (typeof record.next === "string" || record.next === null) &&
    (typeof record.previous === "string" || record.previous === null) &&
    Array.isArray(record.results)
  );
}

async function fetchDirectory<T>(
  endpoint: string,
  params: DirectorySearchParams,
  fallbackError: string,
  signal?: AbortSignal
): Promise<DirectorySearchResult<T>> {
  const queryString = buildDirectoryQueryString(params);

  try {
    const response = await apiFetch(`${endpoint}${queryString}`, {
      method: "GET",
      signal,
      skipUnauthorizedRedirect: true,
    });

    if (response.status === 401) {
      return {
        ok: false,
        unauthenticated: true,
        error: {
          code: "not_authenticated",
          status: 401,
          message: "Your session has expired. Please sign in again.",
        },
      };
    }

    const data = await parseJsonSafe(response);

    if (response.status === 404) {
      const extracted = extractMessage(data, "The requested page is out of range.");
      return {
        ok: false,
        invalidPage: true,
        error: {
          code: "invalid_page",
          status: 404,
          message: extracted.message,
        },
      };
    }

    if (response.ok && isPaginatedPayload<T>(data)) {
      return { ok: true, data };
    }

    const extracted = extractMessage(data, fallbackError);
    return {
      ok: false,
      error: {
        code: extracted.code,
        status: response.status,
        message: extracted.message,
      },
    };
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      return {
        ok: false,
        aborted: true,
        error: { code: "aborted", message: "Request cancelled." },
      };
    }

    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the directory service. Check your connection and try again.",
      },
    };
  }
}

export async function getDoctorDetail(id: string, signal: AbortSignal): Promise<PublicDoctor | null> {
  if (!/^[1-9]\d*$/.test(id) || !Number.isSafeInteger(Number(id))) return null;
  const response = await apiFetch(`/api/doctors/${id}/`, { signal, cache: "no-store" });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Could not load doctor profile");
  const { doctor } = await response.json();
  if (doctor?.id !== Number(id) || !Array.isArray(doctor.availability)) {
    throw new Error("Invalid doctor profile");
  }
  return doctor;
}

export function searchDoctors(
  params: DirectorySearchParams,
  signal?: AbortSignal
): Promise<DirectorySearchResult<PublicDoctor>> {
  return fetchDirectory<PublicDoctor>(
    "/api/doctors/",
    params,
    "Unable to load doctors right now. Please try again.",
    signal
  );
}

export function searchClinics(
  params: DirectorySearchParams,
  signal?: AbortSignal
): Promise<DirectorySearchResult<PublicClinic>> {
  return fetchDirectory<PublicClinic>(
    "/api/clinics/",
    params,
    "Unable to load clinics right now. Please try again.",
    signal
  );
}
