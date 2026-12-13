"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  getMyDoctorProfile,
  updateMyDoctorProfile,
  type DoctorAvailabilitySlot,
  type DoctorProfile,
} from "@/lib/api/doctors";
import { DoctorShell } from "./DoctorShell";
import styles from "./DoctorShell.module.css";

function formatSlotRange(slotStart: string, slotEnd: string): {
  dateLabel: string;
  timeLabel: string;
} {
  const start = new Date(slotStart);
  const end = new Date(slotEnd);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return { dateLabel: slotStart, timeLabel: slotEnd };
  }

  const dateLabel = start.toLocaleDateString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  const startTime = start.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
  const endTime = end.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
  return { dateLabel, timeLabel: `${startTime} – ${endTime}` };
}

export function DoctorProfileForm() {
  const router = useRouter();

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [profile, setProfile] = useState<DoctorProfile | null>(null);

  const [fullName, setFullName] = useState("");
  const [specialty, setSpecialty] = useState("");
  const [city, setCity] = useState("");
  const [consultationFee, setConsultationFee] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [experienceYears, setExperienceYears] = useState("");
  const [bio, setBio] = useState("");
  const [slots, setSlots] = useState<DoctorAvailabilitySlot[]>([]);

  const [newStart, setNewStart] = useState("");
  const [newEnd, setNewEnd] = useState("");
  const [slotError, setSlotError] = useState<string | null>(null);
  const [slotSaving, setSlotSaving] = useState(false);

  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);

  function hydrate(doctor: DoctorProfile) {
    setProfile(doctor);
    setFullName(doctor.full_name);
    setSpecialty(doctor.specialty);
    setCity(doctor.city);
    setConsultationFee(doctor.consultation_fee ?? "");
    setLicenseNumber(doctor.license_number);
    setExperienceYears(
      doctor.experience_years !== null ? String(doctor.experience_years) : ""
    );
    setBio(doctor.bio);
    setSlots(doctor.availability);
  }

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setLoadError(null);
      const result = await getMyDoctorProfile();
      if (!active) return;

      if (result.ok) {
        hydrate(result.doctor);
        setLoading(false);
        return;
      }

      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }

      setLoadError(result.error.message);
      setLoading(false);
    }

    void load();

    return () => {
      active = false;
    };
  }, [router]);

  function buildCandidateSlotsWithNew():
    | { ok: true; nextSlots: DoctorAvailabilitySlot[]; added: boolean }
    | { ok: false; message: string } {
    if (!newStart && !newEnd) {
      return { ok: true, nextSlots: slots, added: false };
    }
    if (!newStart || !newEnd) {
      return {
        ok: false,
        message: "Select both a start date/time and an end date/time.",
      };
    }

    const startDate = new Date(newStart);
    const endDate = new Date(newEnd);
    if (Number.isNaN(startDate.getTime()) || Number.isNaN(endDate.getTime())) {
      return {
        ok: false,
        message: "Enter valid start and end date/time values.",
      };
    }

    if (endDate <= startDate) {
      return {
        ok: false,
        message: "Slot end time must be after slot start time.",
      };
    }

    const startIso = startDate.toISOString();
    const endIso = endDate.toISOString();

    const candidate = [...slots, { slot_start: startIso, slot_end: endIso }].sort(
      (a, b) => Date.parse(a.slot_start) - Date.parse(b.slot_start)
    );

    for (let i = 1; i < candidate.length; i += 1) {
      if (Date.parse(candidate[i].slot_start) < Date.parse(candidate[i - 1].slot_end)) {
        return {
          ok: false,
          message: "This slot overlaps with an existing availability slot.",
        };
      }
    }

    return { ok: true, nextSlots: candidate, added: true };
  }

  async function persistAvailabilitySlots(
    nextSlots: DoctorAvailabilitySlot[],
    successMessage: string,
    clearInputs = false
  ) {
    setSlotSaving(true);
    setSlotError(null);
    setSaveSuccess(null);

    const result = await updateMyDoctorProfile({
      availability: nextSlots.map((slot) => ({
        slot_start: slot.slot_start,
        slot_end: slot.slot_end,
      })),
    });

    setSlotSaving(false);

    if (result.ok) {
      setProfile(result.doctor);
      setSlots(result.doctor.availability);
      if (clearInputs) {
        setNewStart("");
        setNewEnd("");
      }
      setSaveSuccess(successMessage);
      return;
    }

    if (result.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    setSlotError(result.error.message);
  }

  async function handleAddSlot() {
    if (slotSaving || saving) return;
    setSlotError(null);
    if (!newStart || !newEnd) {
      setSlotError("Select both a start date/time and an end date/time.");
      return;
    }

    const built = buildCandidateSlotsWithNew();
    if (!built.ok) {
      setSlotError(built.message);
      return;
    }

    await persistAvailabilitySlots(
      built.nextSlots,
      "Availability slot saved.",
      true
    );
  }

  async function handleRemoveSlot(index: number) {
    if (slotSaving || saving) return;
    const nextSlots = slots.filter((_, idx) => idx !== index);
    await persistAvailabilitySlots(nextSlots, "Availability slot removed.");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || slotSaving) return;

    setSaveError(null);
    setSlotError(null);
    setSaveSuccess(null);

    const builtSlots = buildCandidateSlotsWithNew();
    if (!builtSlots.ok) {
      setSlotError(builtSlots.message);
      setSaveError(builtSlots.message);
      return;
    }

    const trimmedFee = consultationFee.trim();
    if (trimmedFee !== "") {
      const feeNum = Number(trimmedFee);
      if (!Number.isFinite(feeNum) || feeNum < 0) {
        setSaveError("Consultation fee must be a non-negative number.");
        return;
      }
    }

    const trimmedExp = experienceYears.trim();
    let parsedExp: number | null = null;
    if (trimmedExp !== "") {
      const expNum = Number(trimmedExp);
      if (!Number.isInteger(expNum) || expNum < 0 || expNum > 80) {
        setSaveError("Experience years must be a whole number between 0 and 80.");
        return;
      }
      parsedExp = expNum;
    }

    setSaving(true);
    const result = await updateMyDoctorProfile({
      full_name: fullName.trim(),
      specialty: specialty.trim(),
      city: city.trim(),
      consultation_fee: trimmedFee === "" ? null : trimmedFee,
      license_number: licenseNumber.trim(),
      experience_years: parsedExp,
      bio: bio.trim(),
      availability: builtSlots.nextSlots.map((slot) => ({
        slot_start: slot.slot_start,
        slot_end: slot.slot_end,
      })),
    });
    setSaving(false);

    if (result.ok) {
      hydrate(result.doctor);
      if (builtSlots.added) {
        setNewStart("");
        setNewEnd("");
      }
      setSaveSuccess("Profile and availability saved.");
      return;
    }

    if (result.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    setSaveError(result.error.message);
  }

  return (
    <DoctorShell
      breadcrumb="Profile"
      clinicName={profile?.clinic_name}
    >
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>DOCTOR WORKSPACE</p>
          <h1 className={styles.pageTitle}>Doctor profile &amp; availability</h1>
          <p className={styles.pageSubtitle}>
            Manage your clinical profile, consultation fee, and bookable time slots.
          </p>
        </div>

        <div className={styles.headerActions}>
          {profile && (
            <span
              className={
                profile.is_active ? styles.statusActive : styles.statusInactive
              }
            >
              {profile.is_active ? "Active" : "Inactive"}
            </span>
          )}
          {profile && (
            <button
              type="submit"
              form="doctor-profile-form"
              disabled={saving}
              aria-busy={saving}
              className={styles.primaryBtn}
            >
              {saving ? "Saving..." : "Save changes"}
            </button>
          )}
        </div>
      </div>

      {loading && (
        <div className={styles.card} aria-busy="true" aria-label="Loading profile">
          <div className={styles.skeletonBar} style={{ width: "40%", marginBottom: 12 }} />
          <div className={styles.skeletonBar} style={{ width: "80%" }} />
        </div>
      )}

      {!loading && loadError && (
        <div role="alert" className={styles.errorAlert}>
          {loadError}
        </div>
      )}

      {!loading && !loadError && profile && (
        <>
          {saveSuccess && (
            <div role="status" className={styles.successBanner}>
              <span>{saveSuccess}</span>
              <button
                type="button"
                aria-label="Dismiss confirmation"
                onClick={() => setSaveSuccess(null)}
                className={styles.bannerDismiss}
              >
                ×
              </button>
            </div>
          )}

          {saveError && (
            <div role="alert" className={styles.errorAlert}>
              {saveError}
            </div>
          )}

          <form
            id="doctor-profile-form"
            onSubmit={(e) => void handleSubmit(e)}
            className={styles.profileGrid}
            noValidate
          >
            <section className={styles.card} aria-label="Clinical and personal profile">
              <h2 className={styles.cardTitle}>Clinical &amp; personal profile</h2>
              <p className={styles.cardSubtitle}>
                Details shown to patients when searching for active eye-care specialists.
              </p>

              <div className={styles.contextBar}>
                <div>
                  <p className={styles.contextLabel}>Clinic</p>
                  <p className={styles.contextValue}>
                    {profile.clinic_name || `Clinic #${profile.clinic_id}`}
                  </p>
                </div>
                <div>
                  <p className={styles.contextLabel}>Email</p>
                  <p className={styles.contextValue}>{profile.email}</p>
                </div>
                <div>
                  <p className={styles.contextLabel}>Username</p>
                  <p className={styles.contextValue}>@{profile.username}</p>
                </div>
              </div>

              <div className={styles.formGrid}>
                <div className={`${styles.field} ${styles.fieldFull}`}>
                  <label htmlFor="doc-full-name" className={styles.fieldLabel}>
                    Full name
                  </label>
                  <input
                    id="doc-full-name"
                    type="text"
                    maxLength={150}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Dr. Sara Malik"
                    className={styles.input}
                  />
                </div>

                <div className={styles.field}>
                  <label htmlFor="doc-specialty" className={styles.fieldLabel}>
                    Specialty
                  </label>
                  <input
                    id="doc-specialty"
                    type="text"
                    maxLength={100}
                    value={specialty}
                    onChange={(e) => setSpecialty(e.target.value)}
                    placeholder="Retina & Vitreous"
                    className={styles.input}
                  />
                </div>

                <div className={styles.field}>
                  <label htmlFor="doc-city" className={styles.fieldLabel}>
                    City
                  </label>
                  <input
                    id="doc-city"
                    type="text"
                    maxLength={80}
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Lahore"
                    className={styles.input}
                  />
                </div>

                <div className={styles.field}>
                  <label htmlFor="doc-fee" className={styles.fieldLabel}>
                    Consultation fee
                  </label>
                  <input
                    id="doc-fee"
                    type="number"
                    min="0"
                    step="0.01"
                    value={consultationFee}
                    onChange={(e) => setConsultationFee(e.target.value)}
                    placeholder="2500.00"
                    className={styles.input}
                  />
                </div>

                <div className={styles.field}>
                  <label htmlFor="doc-experience" className={styles.fieldLabel}>
                    Experience (years)
                  </label>
                  <input
                    id="doc-experience"
                    type="number"
                    min="0"
                    max="80"
                    step="1"
                    value={experienceYears}
                    onChange={(e) => setExperienceYears(e.target.value)}
                    placeholder="8"
                    className={styles.input}
                  />
                </div>

                <div className={`${styles.field} ${styles.fieldFull}`}>
                  <label htmlFor="doc-license" className={styles.fieldLabel}>
                    License number
                  </label>
                  <input
                    id="doc-license"
                    type="text"
                    maxLength={60}
                    value={licenseNumber}
                    onChange={(e) => setLicenseNumber(e.target.value)}
                    placeholder="PMDC-12345"
                    className={styles.input}
                  />
                </div>

                <div className={`${styles.field} ${styles.fieldFull}`}>
                  <label htmlFor="doc-bio" className={styles.fieldLabel}>
                    Bio
                  </label>
                  <textarea
                    id="doc-bio"
                    value={bio}
                    onChange={(e) => setBio(e.target.value)}
                    placeholder="Share your clinical background, subspecialty focus, and areas of care."
                    className={styles.textarea}
                  />
                </div>
              </div>
            </section>

            <section className={styles.card} aria-label="Availability slots">
              <h2 className={styles.cardTitle}>Availability slots</h2>
              <p className={styles.cardSubtitle}>
                Add or remove non-overlapping time windows (`availability_slot`) — each change saves directly to your schedule.
              </p>

              <div className={styles.slotComposer}>
                {slotError && (
                  <div role="alert" className={styles.errorAlert}>
                    {slotError}
                  </div>
                )}

                <div className={styles.field}>
                  <label htmlFor="slot-start" className={styles.fieldLabel}>
                    Start date &amp; time
                  </label>
                  <input
                    id="slot-start"
                    type="datetime-local"
                    value={newStart}
                    onChange={(e) => setNewStart(e.target.value)}
                    className={styles.input}
                  />
                </div>

                <div className={styles.field}>
                  <label htmlFor="slot-end" className={styles.fieldLabel}>
                    End date &amp; time
                  </label>
                  <input
                    id="slot-end"
                    type="datetime-local"
                    value={newEnd}
                    onChange={(e) => setNewEnd(e.target.value)}
                    className={styles.input}
                  />
                </div>

                <button
                  type="button"
                  onClick={() => void handleAddSlot()}
                  disabled={slotSaving || saving}
                  aria-busy={slotSaving}
                  className={styles.secondaryBtn}
                >
                  {slotSaving ? "Saving slot..." : "+ Add availability slot"}
                </button>
              </div>

              {slots.length === 0 ? (
                <div className={styles.emptySlots}>
                  No availability slots added yet.
                </div>
              ) : (
                <ul className={styles.slotList}>
                  {slots.map((slot, index) => {
                    const { dateLabel, timeLabel } = formatSlotRange(
                      slot.slot_start,
                      slot.slot_end
                    );
                    return (
                      <li
                        key={`${slot.slot_start}-${slot.slot_end}-${index}`}
                        className={styles.slotItem}
                      >
                        <div>
                          <p className={styles.slotTime}>{dateLabel}</p>
                          <p className={styles.slotSub}>{timeLabel}</p>
                        </div>
                        <button
                          type="button"
                          onClick={() => void handleRemoveSlot(index)}
                          disabled={slotSaving || saving}
                          className={styles.removeBtn}
                        >
                          Remove
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>
          </form>
        </>
      )}
    </DoctorShell>
  );
}
