import { apiFetch } from "./auth";

export interface DoctorResult {
  id: number;
  first_name: string;
  last_name: string;
  full_name: string;
  specialty: string;
  clinic_name: string;
  city: string;
}

export interface ClinicDoctorResult extends DoctorResult {
  username: string;
  email: string;
}

export interface ClinicResult {
  id: number;
  name: string;
  city: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface DirectoryError {
  code: string;
  message: string;
}

export type DirectoryResult<T> =
  | { ok: true; data: Paginated<T> }
  | { ok: false; error: DirectoryError };

export interface DoctorSearchParams {
  q?: string;
  city?: string;
  specialty?: string;
  page?: number;
}

export interface ClinicSearchParams {
  q?: string;
  city?: string;
  page?: number;
}

export interface CreateDoctorInput {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  specialty: string;
}

export type CreateDoctorResult =
  | { ok: true; message: string; doctor: ClinicDoctorResult }
  | { ok: false; error: DirectoryError };

async function parseJsonSafe(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function toDirectoryError(status: number, data: unknown): DirectoryError {
  if (data && typeof data === "object") {
    const record = data as Record<string, unknown>;
    if (typeof record.message === "string") {
      return {
        code: typeof record.code === "string" ? record.code : "server_error",
        message: record.message,
      };
    }
  }
  if (status === 401) {
    return {
      code: "not_authenticated",
      message: "Your session has expired. Please sign in again.",
    };
  }
  if (status === 403) {
    return {
      code: "forbidden",
      message: "You don't have permission to view this.",
    };
  }
  return {
    code: "server_error",
    message: "Something went wrong. Please try again.",
  };
}

async function fetchDirectory<T>(url: string): Promise<DirectoryResult<T>> {
  try {
    const response = await apiFetch(url);
    const data = await parseJsonSafe(response);

    if (
      response.ok &&
      data &&
      typeof data === "object" &&
      "results" in data &&
      "count" in data
    ) {
      return { ok: true, data: data as Paginated<T> };
    }
    return { ok: false, error: toDirectoryError(response.status, data) };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn't reach Retara. Check your connection and try again.",
      },
    };
  }
}

function buildQuery(params: object): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      query.set(key, String(value));
    }
  }
  const serialized = query.toString();
  return serialized ? `?${serialized}` : "";
}

export async function searchDoctors(
  params: DoctorSearchParams = {}
): Promise<DirectoryResult<DoctorResult>> {
  return fetchDirectory<DoctorResult>(
    `/api/doctors/search/${buildQuery(params)}`
  );
}

export async function searchClinics(
  params: ClinicSearchParams = {}
): Promise<DirectoryResult<ClinicResult>> {
  return fetchDirectory<ClinicResult>(
    `/api/clinics/search/${buildQuery(params)}`
  );
}

export async function listClinicDoctors(
  params: { page?: number } = {}
): Promise<DirectoryResult<ClinicDoctorResult>> {
  return fetchDirectory<ClinicDoctorResult>(
    `/api/clinics/doctors/${buildQuery(params)}`
  );
}

export async function createDoctor(
  input: CreateDoctorInput
): Promise<CreateDoctorResult> {
  try {
    const response = await apiFetch("/api/clinics/doctors/", {
      method: "POST",
      body: JSON.stringify(input),
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);

    if (response.ok && data && typeof data === "object") {
      const record = data as Record<string, unknown>;
      const doctor = record.doctor as ClinicDoctorResult | undefined;
      if (doctor && typeof record.message === "string") {
        return { ok: true, message: record.message, doctor };
      }
      return {
        ok: false,
        error: {
          code: "server_error",
          message: "Received an unexpected response from the server.",
        },
      };
    }

    if (response.status === 401) {
      return {
        ok: false,
        error: {
          code: "not_authenticated",
          message: "Your session has expired. Please sign in again.",
        },
      };
    }
    return { ok: false, error: toDirectoryError(response.status, data) };
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message:
          "We couldn't reach Retara. Check your connection and try again.",
      },
    };
  }
}
