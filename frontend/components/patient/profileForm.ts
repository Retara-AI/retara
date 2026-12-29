import type { PatientProfile, ProfileChanges, ProfileErrors } from "@/lib/api/patients";

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

function parseIsoDate(value: string): [number, number, number] | null {
  if (!ISO_DATE_RE.test(value)) return null;
  const [year, month, day] = value.split("-").map(Number);
  const parsed = new Date(Date.UTC(year, month - 1, day));
  if (
    parsed.getUTCFullYear() !== year ||
    parsed.getUTCMonth() !== month - 1 ||
    parsed.getUTCDate() !== day
  ) {
    return null;
  }
  return [year, month, day];
}

/**
 * Mirrors Django's Patient.age calculation (completed years as of local date).
 * Used strictly for live read-only preview; never sent in PATCH payloads.
 */
export function calculateAge(dateOfBirth: string | null, today: string): number | null {
  if (!dateOfBirth) return null;
  const born = parseIsoDate(dateOfBirth);
  const current = parseIsoDate(today);
  if (!born || !current || dateOfBirth > today) return null;
  const [bornYear, bornMonth, bornDay] = born;
  const [todayYear, todayMonth, todayDay] = current;
  let age = todayYear - bornYear;
  if (todayMonth < bornMonth || (todayMonth === bornMonth && todayDay < bornDay)) {
    age -= 1;
  }
  return age;
}

export function prepareProfile(saved: PatientProfile, draft: PatientProfile, today: string) {
  const changes: ProfileChanges = {};
  const errors: ProfileErrors = {};
  const name = draft.full_name.trim();
  const phone = draft.phone.trim();
  const city = draft.city.trim();

  // Legacy accounts may have no name. Leave it omitted until supplied.
  if (name !== saved.full_name) {
    if (!name || [...name].length > 150) {
      errors.full_name = ["Enter a full name of 1 to 150 characters."];
    }
    changes.full_name = name;
  }
  if (draft.date_of_birth !== saved.date_of_birth) {
    if (draft.date_of_birth && (draft.date_of_birth.length > 10 || draft.date_of_birth > today)) {
      errors.date_of_birth = ["Date of birth cannot be in the future."];
    }
    changes.date_of_birth = draft.date_of_birth;
  }
  if (phone !== saved.phone) {
    if (phone && (phone.length > 30 || !/^\+?(?:[() -]*[0-9]){7,15}$/.test(phone))) {
      errors.phone = ["Use 7–15 digits, optional spaces, parentheses, hyphens or a leading +. End with a digit."];
    }
    changes.phone = phone;
  }
  if (city !== saved.city) {
    if ([...city].length > 80) errors.city = ["Enter at most 80 characters."];
    changes.city = city;
  }
  if (draft.gender !== saved.gender) changes.gender = draft.gender;

  if ((draft.diabetes ?? null) !== (saved.diabetes ?? null)) {
    changes.diabetes = draft.diabetes ?? null;
  }
  if ((draft.hypertension ?? null) !== (saved.hypertension ?? null)) {
    changes.hypertension = draft.hypertension ?? null;
  }

  const allergies = (draft.allergies ?? "").trim();
  if (allergies !== (saved.allergies ?? "")) {
    if ([...allergies].length > 1000) {
      errors.allergies = ["Enter at most 1,000 characters."];
    }
    changes.allergies = allergies;
  }

  const medications = (draft.medications ?? "").trim();
  if (medications !== (saved.medications ?? "")) {
    if ([...medications].length > 1000) {
      errors.medications = ["Enter at most 1,000 characters."];
    }
    changes.medications = medications;
  }

  const healthNotes = (draft.health_notes ?? "").trim();
  if (healthNotes !== (saved.health_notes ?? "")) {
    if ([...healthNotes].length > 2000) {
      errors.health_notes = ["Enter at most 2,000 characters."];
    }
    changes.health_notes = healthNotes;
  }

  return { changes, errors };
}
