"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  getMyDoctorProfile,
  updateMyDoctorProfile,
  type DoctorProfile,
} from "@/lib/api/doctors";
import { DoctorShell } from "./DoctorShell";
import styles from "./DoctorShell.module.css";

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

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;

    setSaveError(null);
    setSaveSuccess(null);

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
    });
    setSaving(false);

    if (result.ok) {
      hydrate(result.doctor);
      setSaveSuccess("Doctor profile saved.");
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
          <h1 className={styles.pageTitle}>Doctor profile</h1>
          <p className={styles.pageSubtitle}>
            Manage your clinical profile and consultation fee.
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

              <div className={styles.cardFooterActions}>
                <button
                  type="submit"
                  disabled={saving}
                  aria-busy={saving}
                  className={styles.primaryBtn}
                >
                  {saving ? "Saving..." : "Save changes"}
                </button>
              </div>
            </section>

            <section className={styles.card} aria-label="Availability slots">
              <div className={styles.cardHeaderRow}>
                <div>
                  <h2 className={styles.cardTitle}>Availability slots</h2>
                  <p className={styles.cardSubtitle}>
                    Manage your bookable consultation windows in one dedicated view.
                  </p>
                </div>
                <span className={styles.statusActive}>
                  {profile.availability.length} scheduled
                </span>
              </div>

              <div className={styles.slotComposer}>
                <p className={styles.slotHelperText}>
                  Add, edit, or remove future availability windows (minimum 45
                  minutes each) on the Availability slots page.
                </p>
                <Link href="/doctor/availability" className={styles.secondaryBtn}>
                  Manage availability slots →
                </Link>
              </div>
            </section>
          </form>
        </>
      )}
    </DoctorShell>
  );
}
