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
}

export type ProfileChanges = Partial<Omit<PatientProfile, "age">>;
export type ProfileErrors = Partial<Record<keyof ProfileChanges, string[]>>;

type ProfileResult =
  | { ok: true; patient: PatientProfile }
  | { ok: false; message: string; fields?: ProfileErrors };

const url = "/api/patients/me/profile/";

export async function requestPatientProfile(changes?: ProfileChanges): Promise<ProfileResult> {
  const action = changes ? "save" : "load";
  try {
    const response = await apiFetch(url, changes
      ? { method: "PATCH", body: JSON.stringify(changes) }
      : { cache: "no-store" });
    const data = await response.json().catch(() => null);
    if (response.ok && typeof data?.patient?.full_name === "string") {
      return { ok: true, patient: data.patient };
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
