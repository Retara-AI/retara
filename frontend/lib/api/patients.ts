import { apiFetch } from "@/lib/api/auth";

export const genders = {
  "": "Not specified",
  female: "Female",
  male: "Male",
  other: "Other",
  undisclosed: "Undisclosed",
};

export interface PatientProfile {
  full_name: string;
  date_of_birth: string | null;
  age: number | null;
  gender: keyof typeof genders;
  phone: string;
  city: string;
  diabetes: boolean | null;
  hypertension: boolean | null;
  allergies: string;
  medications: string;
  health_notes: string;
}

export type ProfileChanges = Partial<Omit<PatientProfile, "age">>;
export type ProfileErrors = Partial<Record<keyof ProfileChanges, string[]>>;

type ProfileResult =
  | { ok: true; patient: PatientProfile }
  | { ok: false; message: string; fields?: ProfileErrors };

const url = "/api/patients/me/profile/";

function normalizePatientProfile(raw: Partial<PatientProfile> & { full_name: string }): PatientProfile {
  return {
    full_name: raw.full_name,
    date_of_birth: raw.date_of_birth ?? null,
    age: raw.age ?? null,
    gender: raw.gender ?? "",
    phone: raw.phone ?? "",
    city: raw.city ?? "",
    diabetes: typeof raw.diabetes === "boolean" ? raw.diabetes : null,
    hypertension: typeof raw.hypertension === "boolean" ? raw.hypertension : null,
    allergies: typeof raw.allergies === "string" ? raw.allergies : "",
    medications: typeof raw.medications === "string" ? raw.medications : "",
    health_notes: typeof raw.health_notes === "string" ? raw.health_notes : "",
  };
}

export async function requestPatientProfile(changes?: ProfileChanges): Promise<ProfileResult> {
  const action = changes ? "save" : "load";
  try {
    const response = await apiFetch(url, changes
      ? { method: "PATCH", body: JSON.stringify(changes) }
      : { cache: "no-store" });
    const data = await response.json().catch(() => null);
    if (response.ok && typeof data?.patient?.full_name === "string") {
      return { ok: true, patient: normalizePatientProfile(data.patient) };
    }
    if (response.status === 400) {
      return {
        ok: false,
        fields: data?.fields,
        message: data?.fields?.non_field_errors?.[0] ?? data?.message ?? "Check your details and try again.",
      };
    }
    // apiFetch handles session expiry and the forced-password-change redirect.
    if (response.status === 401) {
      return { ok: false, message: "Your session expired. Please sign in again." };
    }
    if (response.status === 403) {
      return { ok: false, message: "Request denied. Please sign in again with a Patient account." };
    }
    return { ok: false, message: `Unable to ${action} your profile. Please try again.` };
  } catch {
    return { ok: false, message: `Unable to ${action} your profile. Check your connection and try again.` };
  }
}
