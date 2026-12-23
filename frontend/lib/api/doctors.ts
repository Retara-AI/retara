import { apiFetch } from "@/lib/api/auth";

export interface DoctorAvailabilitySlot {
  id?: number;
  slot_start: string;
  slot_end: string;
}

export interface DoctorProfile {
  id: number;
  user_id: number;
  username: string;
  email: string;
  full_name: string;
  clinic_id: number;
  clinic_name: string;
  specialty: string;
  city: string;
  consultation_fee: string | null;
  fee: string | null;
  license_number: string;
  experience_years: number | null;
  bio: string;
  availability: DoctorAvailabilitySlot[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UpdateDoctorProfileInput {
  full_name?: string;
  specialty?: string;
  city?: string;
  consultation_fee?: string | null;
  license_number?: string;
  experience_years?: number | null;
  bio?: string;
  availability?: { slot_start: string; slot_end: string }[];
}

export type DoctorErrorCode =
  | "not_authenticated"
  | "forbidden"
  | "doctor_profile_not_found"
  | "slot_not_found"
  | "validation_error"
  | "invalid_availability"
  | "overlapping_availability"
  | "network_error"
  | "server_error";

export interface DoctorApiError {
  code: DoctorErrorCode;
  message: string;
  status?: number;
}

export type DoctorProfileResult =
  | { ok: true; doctor: DoctorProfile }
  | {
      ok: false;
      unauthenticated?: true;
      forbidden?: true;
      error: DoctorApiError;
    };

async function parseJsonSafe(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function extractError(
  data: unknown,
  status: number,
  fallbackMessage: string
): DoctorApiError {
  const record =
    data && typeof data === "object"
      ? (data as Record<string, unknown>)
      : {};
  const rawCode = typeof record.code === "string" ? record.code : "";
  const message =
    typeof record.message === "string" ? record.message : fallbackMessage;

  const knownCodes: DoctorErrorCode[] = [
    "not_authenticated",
    "forbidden",
    "doctor_profile_not_found",
    "slot_not_found",
    "validation_error",
    "invalid_availability",
    "overlapping_availability",
  ];

  const code: DoctorErrorCode = knownCodes.includes(rawCode as DoctorErrorCode)
    ? (rawCode as DoctorErrorCode)
    : status === 400
      ? "validation_error"
      : "server_error";

  return { code, message, status };
}

function handleProfileResponse(
  response: Response,
  data: unknown,
  fallbackMessage: string
): DoctorProfileResult {
  if (response.status === 401) {
    return {
      ok: false,
      unauthenticated: true,
      error: extractError(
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
      error: extractError(
        data,
        403,
        "Only doctor accounts can access this resource."
      ),
    };
  }

  if (response.ok) {
    const doctor = (data as { doctor?: DoctorProfile } | null)?.doctor;
    if (doctor && typeof doctor.id === "number") {
      return { ok: true, doctor };
    }
  }

  return {
    ok: false,
    error: extractError(data, response.status, fallbackMessage),
  };
}

export async function getMyDoctorProfile(): Promise<DoctorProfileResult> {
  try {
    const response = await apiFetch("/api/doctors/me/profile/", {
      method: "GET",
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);
    return handleProfileResponse(
      response,
      data,
      "Unable to load your doctor profile right now."
    );
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to load your doctor profile.",
      },
    };
  }
}

export async function updateMyDoctorProfile(
  payload: UpdateDoctorProfileInput
): Promise<DoctorProfileResult> {
  try {
    const response = await apiFetch("/api/doctors/me/profile/", {
      method: "PATCH",
      body: JSON.stringify(payload),
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);
    return handleProfileResponse(
      response,
      data,
      "Unable to save your doctor profile. Please review the fields and try again."
    );
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to save your changes.",
      },
    };
  }
}

export interface SlotMutationInput {
  slot_start: string;
  slot_end: string;
}

export type DoctorSlotsListResult =
  | { ok: true; slots: DoctorAvailabilitySlot[] }
  | {
      ok: false;
      unauthenticated?: true;
      forbidden?: true;
      error: DoctorApiError;
    };

export type DoctorSlotResult =
  | { ok: true; slot: DoctorAvailabilitySlot }
  | {
      ok: false;
      unauthenticated?: true;
      forbidden?: true;
      error: DoctorApiError;
    };

export type DeleteSlotResult =
  | { ok: true }
  | {
      ok: false;
      unauthenticated?: true;
      forbidden?: true;
      error: DoctorApiError;
    };

function authFailureOrError(
  response: Response,
  data: unknown,
  fallbackMessage: string
) {
  if (response.status === 401) {
    return {
      ok: false as const,
      unauthenticated: true as const,
      error: extractError(
        data,
        401,
        "Your session has expired. Please sign in again."
      ),
    };
  }
  if (response.status === 403) {
    return {
      ok: false as const,
      forbidden: true as const,
      error: extractError(
        data,
        403,
        "Only doctor accounts can manage availability slots."
      ),
    };
  }
  return {
    ok: false as const,
    error: extractError(data, response.status, fallbackMessage),
  };
}

export async function listMyDoctorSlots(): Promise<DoctorSlotsListResult> {
  try {
    const response = await apiFetch("/api/doctors/me/slots/", {
      method: "GET",
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);
    if (response.ok) {
      const slots = (data as { slots?: DoctorAvailabilitySlot[] } | null)?.slots;
      if (Array.isArray(slots)) {
        return { ok: true, slots };
      }
    }
    return authFailureOrError(
      response,
      data,
      "Unable to load your availability slots right now."
    );
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to load your availability slots.",
      },
    };
  }
}

export async function createMyDoctorSlot(
  payload: SlotMutationInput
): Promise<DoctorSlotResult> {
  try {
    const response = await apiFetch("/api/doctors/me/slots/", {
      method: "POST",
      body: JSON.stringify(payload),
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);
    if (response.ok) {
      const slot = (data as { slot?: DoctorAvailabilitySlot } | null)?.slot;
      if (slot) {
        return { ok: true, slot };
      }
    }
    return authFailureOrError(
      response,
      data,
      "Unable to add this availability slot."
    );
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to add this availability slot.",
      },
    };
  }
}

export async function updateMyDoctorSlot(
  slotId: number,
  payload: Partial<SlotMutationInput>
): Promise<DoctorSlotResult> {
  try {
    const response = await apiFetch(`/api/doctors/me/slots/${slotId}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
      skipUnauthorizedRedirect: true,
    });
    const data = await parseJsonSafe(response);
    if (response.ok) {
      const slot = (data as { slot?: DoctorAvailabilitySlot } | null)?.slot;
      if (slot) {
        return { ok: true, slot };
      }
    }
    return authFailureOrError(
      response,
      data,
      "Unable to update this availability slot."
    );
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to update this availability slot.",
      },
    };
  }
}

export async function deleteMyDoctorSlot(
  slotId: number
): Promise<DeleteSlotResult> {
  try {
    const response = await apiFetch(`/api/doctors/me/slots/${slotId}/`, {
      method: "DELETE",
      skipUnauthorizedRedirect: true,
    });
    if (response.status === 204 || response.ok) {
      return { ok: true };
    }
    const data = await parseJsonSafe(response);
    return authFailureOrError(
      response,
      data,
      "Unable to remove this availability slot."
    );
  } catch {
    return {
      ok: false,
      error: {
        code: "network_error",
        message: "Unable to reach the server to remove this availability slot.",
      },
    };
  }
}
