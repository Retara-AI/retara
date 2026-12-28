"use client";

import { useEffect, useMemo, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import {
  genders,
  requestPatientProfile,
  type PatientProfile,
  type ProfileErrors,
} from "@/lib/api/patients";
import { PatientShell } from "./PatientShell";
import { calculateAge, prepareProfile } from "./profileForm";
import styles from "./PatientProfilePage.module.css";

const GENDER_OPTIONS = (Object.entries(genders) as [keyof typeof genders, string][]).map(
  ([value, label]) => ({
    value,
    label: value === "" ? "Select gender" : label,
  })
);

function getLocalToday(): string {
  // Match Django's local date (Asia/Karachi).
  return new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Karachi" });
}

function formatAgeLabel(age: number | null): string {
  if (age === null) return "Calculated automatically";
  return `${age} ${age === 1 ? "year" : "years"}`;
}

const booleanHealthFields = [
  { key: "diabetes", label: "Diabetes status" },
  { key: "hypertension", label: "Hypertension status" },
] as const;

const textHealthFields = [
  {
    key: "allergies",
    label: "Allergies",
    maxLength: 1000,
    rows: 2,
    placeholder: "e.g. Penicillin, sulfa drugs, pollen (optional)",
  },
  {
    key: "medications",
    label: "Current medications",
    maxLength: 1000,
    rows: 2,
    placeholder: "e.g. Metformin 500mg, artificial tears (optional)",
  },
  {
    key: "health_notes",
    label: "Health notes",
    maxLength: 2000,
    rows: 3,
    placeholder: "Any additional eye or general health context for your doctor (optional)",
  },
] as const;

function healthBooleanToSelectValue(value: boolean | null): "" | "true" | "false" {
  if (value === true) return "true";
  if (value === false) return "false";
  return "";
}

function selectValueToHealthBoolean(value: string): boolean | null {
  if (value === "true") return true;
  if (value === "false") return false;
  return null;
}

export function PatientProfilePage() {
  const [name, setName] = useState<string>();
  return (
    <PatientShell breadcrumb="Profile" profileName={name}>
      <Profile onSaved={setName} />
    </PatientShell>
  );
}

function Profile({ onSaved }: { onSaved: (name: string) => void }) {
  const [profile, setProfile] = useState<PatientProfile>();
  const [draft, setDraft] = useState<PatientProfile>();
  const [attempt, setAttempt] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [errors, setErrors] = useState<ProfileErrors>({});
  const [dateFocused, setDateFocused] = useState(false);
  const [dateBadInput, setDateBadInput] = useState(false);

  const formRef = useRef<HTMLFormElement>(null);
  const dateInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    void requestPatientProfile().then((result) => {
      if (!active) return;
      if (result.ok) {
        setProfile(result.patient);
        setDraft(result.patient);
      } else {
        setError(result.message);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [attempt]);

  const today = getLocalToday();

  const hasChanges = useMemo(() => {
    if (!profile || !draft) return false;
    return Object.keys(prepareProfile(profile, draft, today).changes).length > 0;
  }, [profile, draft, today]);

  const calculatedAge = useMemo(() => {
    if (!profile || !draft || dateBadInput) return null;
    if (!draft.date_of_birth) return null;
    if (draft.date_of_birth === profile.date_of_birth && profile.age !== null) {
      return profile.age;
    }
    return calculateAge(draft.date_of_birth, today);
  }, [profile, draft, today, dateBadInput]);

  function showErrors(fieldErrors: ProfileErrors) {
    setErrors(fieldErrors);
    requestAnimationFrame(() => {
      formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
    });
  }

  function updateField<K extends keyof Omit<PatientProfile, "age">>(
    key: K,
    value: PatientProfile[K]
  ) {
    if (!draft) return;
    setDraft({ ...draft, [key]: value });
    setErrors({ ...errors, [key]: undefined });
    setError("");
    setSuccess(null);
    setNotice(null);
  }

  function handleChange(key: keyof Omit<PatientProfile, "age">) {
    return (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      const raw = event.target.value;
      if (key === "date_of_birth") {
        updateField("date_of_birth", raw ? raw : null);
      } else if (key === "gender") {
        updateField("gender", raw as PatientProfile["gender"]);
      } else {
        updateField(key, raw);
      }
    };
  }

  function handleDiscard() {
    if (!profile) return;
    setDraft(profile);
    setDateBadInput(false);
    setErrors({});
    setError("");
    setSuccess(null);
    setNotice(null);
  }

  function handleOpenDatePicker() {
    const input = dateInputRef.current;
    if (!input || saving) return;
    input.focus();
    if (typeof input.showPicker === "function") {
      try {
        input.showPicker();
      } catch {
        // Browsers may reject showPicker outside supported contexts; focus is sufficient.
      }
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile || !draft || saving) return;

    setError("");
    setSuccess(null);
    setNotice(null);

    const { changes, errors: validationErrors } = prepareProfile(profile, draft, today);
    const birthDate = event.currentTarget.querySelector<HTMLInputElement>("#date_of_birth");
    if (birthDate?.validity.badInput) {
      validationErrors.date_of_birth = ["Enter a valid date of birth."];
    }

    if (Object.keys(validationErrors).length) {
      showErrors(validationErrors);
      return;
    }

    if (!Object.keys(changes).length) {
      setErrors({});
      setNotice("No changes to save.");
      return;
    }

    setSaving(true);
    const result = await requestPatientProfile(changes);
    setSaving(false);

    if (!result.ok) {
      setError(result.message);
      showErrors(result.fields ?? {});
      return;
    }

    setProfile(result.patient);
    setDraft(result.patient);
    setErrors({});
    onSaved(result.patient.full_name);
    setSuccess("Profile saved.");
  }

  function handleRetry() {
    setError("");
    setLoading(true);
    setAttempt((prev) => prev + 1);
  }

  return (
    <div className={styles.page}>
      <header className={styles.pageHeader}>
        <h1 className={styles.title}>My profile</h1>
        <p className={styles.subtitle}>Manage your personal and contact information.</p>
      </header>

      {loading && (
        <div
          className={styles.card}
          role="status"
          aria-busy="true"
          aria-label="Loading profile"
        >
          <div className={styles.cardBody}>
            <div className={styles.skeletonBar} style={{ width: "32%" }} />
            <div className={styles.skeletonBar} style={{ width: "100%", height: 42 }} />
            <div className={styles.skeletonRow}>
              <div className={styles.skeletonBar} style={{ height: 42 }} />
              <div className={styles.skeletonBar} style={{ height: 42 }} />
            </div>
            <div className={styles.skeletonBar} style={{ width: "48%", height: 42 }} />
          </div>
        </div>
      )}

      {!loading && error && (
        <div role="alert" className={styles.errorAlert}>
          <span>{error}</span>
          {!profile && (
            <button type="button" className={styles.retryBtn} onClick={handleRetry}>
              Retry
            </button>
          )}
        </div>
      )}
      {!loading && success && (
        <div role="status" className={styles.successBanner}>
          <span>{success}</span>
          <button
            type="button"
            aria-label="Dismiss confirmation"
            onClick={() => setSuccess(null)}
            className={styles.bannerDismiss}
          >
            ×
          </button>
        </div>
      )}

      {!loading && notice && (
        <div role="status" className={styles.infoBanner}>
          <span>{notice}</span>
          <button
            type="button"
            aria-label="Dismiss notice"
            onClick={() => setNotice(null)}
            className={styles.bannerDismiss}
          >
            ×
          </button>
        </div>
      )}

      {!loading && profile && draft && (
        <form
          ref={formRef}
          className={styles.formStack}
          onSubmit={(e) => void save(e)}
          noValidate
          aria-busy={saving}
        >
          <section className={styles.card} aria-labelledby="personal-info-heading">
            <div className={styles.cardHeader}>
              <h2 id="personal-info-heading" className={styles.cardTitle}>
                Personal information
              </h2>
            </div>

            <div className={styles.cardBody}>
              <div className={styles.personalGrid}>
                <div className={`${styles.field} ${styles.fieldFull}`}>
                  <label className={styles.fieldLabel} htmlFor="full_name">
                    Full name
                  </label>
                  <input
                    id="full_name"
                    name="full_name"
                    type="text"
                    autoComplete="name"
                    value={draft.full_name}
                    onChange={handleChange("full_name")}
                    disabled={saving}
                    placeholder="Enter your full name"
                    className={`${styles.input} ${errors.full_name ? styles.inputError : ""}`}
                    aria-invalid={Boolean(errors.full_name)}
                    aria-describedby={errors.full_name ? "full_name-error" : undefined}
                  />
                  {errors.full_name && (
                    <p role="alert" id="full_name-error" className={styles.fieldError}>
                      {errors.full_name.join(" ")}
                    </p>
                  )}
                </div>
                <div className={styles.field}>
                  <label className={styles.fieldLabel} htmlFor="gender">
                    Gender
                  </label>
                  <div className={styles.controlWrap}>
                    <select
                      id="gender"
                      name="gender"
                      value={draft.gender}
                      onChange={handleChange("gender")}
                      disabled={saving}
                      className={`${styles.select} ${
                        draft.gender === "" ? styles.controlPlaceholder : ""
                      } ${errors.gender ? styles.inputError : ""}`}
                      aria-invalid={Boolean(errors.gender)}
                      aria-describedby={errors.gender ? "gender-error" : undefined}
                    >
                      {GENDER_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                    <span className={styles.chevronIcon} aria-hidden="true">
                      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                        <path
                          d="M4 6L8 10L12 6"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                  </div>
                  {errors.gender && (
                    <p role="alert" id="gender-error" className={styles.fieldError}>
                      {errors.gender.join(" ")}
                    </p>
                  )}
                </div>

                <div className={styles.field}>
                  <label className={styles.fieldLabel} htmlFor="date_of_birth">
                    Date of birth
                  </label>
                  <div className={styles.controlWrap}>
                    <button
                      type="button"
                      tabIndex={-1}
                      aria-hidden="true"
                      className={styles.calendarBtn}
                      onClick={handleOpenDatePicker}
                      disabled={saving}
                    >
                      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                        <rect
                          x="2.25"
                          y="3.25"
                          width="11.5"
                          height="10.5"
                          rx="1.8"
                          stroke="currentColor"
                          strokeWidth="1.35"
                        />
                        <path
                          d="M5.25 1.75V4.25M10.75 1.75V4.25M2.25 6.5H13.75"
                          stroke="currentColor"
                          strokeWidth="1.35"
                          strokeLinecap="round"
                        />
                      </svg>
                    </button>
                    <input
                      ref={dateInputRef}
                      id="date_of_birth"
                      name="date_of_birth"
                      type="date"
                      autoComplete="bday"
                      max={today}
                      value={draft.date_of_birth ?? ""}
                      onChange={(e) => {
                        setDateBadInput(e.currentTarget.validity.badInput);
                        handleChange("date_of_birth")(e);
                      }}
                      onFocus={() => setDateFocused(true)}
                      onBlur={(e) => {
                        setDateFocused(false);
                        setDateBadInput(e.currentTarget.validity.badInput);
                      }}
                      disabled={saving}
                      className={`${styles.input} ${styles.dateInput} ${
                        !draft.date_of_birth && !dateFocused && !dateBadInput
                          ? styles.dateEmpty
                          : ""
                      } ${errors.date_of_birth ? styles.inputError : ""}`}
                      aria-invalid={Boolean(errors.date_of_birth)}
                      aria-describedby={errors.date_of_birth ? "date_of_birth-error" : undefined}
                    />
                    {!draft.date_of_birth && !dateFocused && !dateBadInput && (
                      <span className={styles.datePlaceholder} aria-hidden="true">
                        Select date
                      </span>
                    )}
                    <span className={styles.chevronIcon} aria-hidden="true">
                      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                        <path
                          d="M4 6L8 10L12 6"
                          stroke="currentColor"
                          strokeWidth="1.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                  </div>
                  {errors.date_of_birth && (
                    <p role="alert" id="date_of_birth-error" className={styles.fieldError}>
                      {errors.date_of_birth.join(" ")}
                    </p>
                  )}
                </div>

                <div className={styles.field}>
                  <label className={styles.fieldLabel} htmlFor="age">
                    Age
                  </label>
                  <output
                    id="age"
                    htmlFor="date_of_birth"
                    className={`${styles.ageOutput} ${
                      calculatedAge === null ? styles.agePlaceholder : ""
                    }`}
                  >
                    {formatAgeLabel(calculatedAge)}
                  </output>
                </div>
              </div>
            </div>
          </section>

          <section className={styles.card} aria-labelledby="contact-info-heading">
            <div className={styles.cardHeader}>
              <h2 id="contact-info-heading" className={styles.cardTitle}>
                Contact information
              </h2>
            </div>

            <div className={styles.cardBody}>
              <div className={styles.contactStack}>
                <div className={styles.field}>
                  <label className={styles.fieldLabel} htmlFor="phone">
                    Phone number
                  </label>
                  <input
                    id="phone"
                    name="phone"
                    type="tel"
                    autoComplete="tel"
                    value={draft.phone}
                    onChange={handleChange("phone")}
                    disabled={saving}
                    placeholder="Enter phone number"
                    className={`${styles.input} ${errors.phone ? styles.inputError : ""}`}
                    aria-invalid={Boolean(errors.phone)}
                    aria-describedby={errors.phone ? "phone-error" : undefined}
                  />
                  {errors.phone && (
                    <p role="alert" id="phone-error" className={styles.fieldError}>
                      {errors.phone.join(" ")}
                    </p>
                  )}
                </div>

                <div className={styles.field}>
                  <label className={styles.fieldLabel} htmlFor="city">
                    City
                  </label>
                  <input
                    id="city"
                    name="city"
                    type="text"
                    autoComplete="address-level2"
                    value={draft.city}
                    onChange={handleChange("city")}
                    disabled={saving}
                    placeholder="Enter city"
                    className={`${styles.input} ${errors.city ? styles.inputError : ""}`}
                    aria-invalid={Boolean(errors.city)}
                    aria-describedby={errors.city ? "city-error" : undefined}
                  />
                  {errors.city && (
                    <p role="alert" id="city-error" className={styles.fieldError}>
                      {errors.city.join(" ")}
                    </p>
                  )}
                </div>
              </div>
            </div>
          </section>

          <section className={styles.card} aria-labelledby="health-info-heading">
            <div className={styles.cardHeader}>
              <h2 id="health-info-heading" className={styles.cardTitle}>
                Health information
              </h2>
            </div>

            <div className={styles.cardBody}>
              <p className={styles.privacyNote} role="note">
                All health information fields are optional and visible only to you and
                authorized doctors.
              </p>

              <div className={styles.personalGrid}>
                {booleanHealthFields.map(({ key, label }) => {
                  const messages = errors[key];
                  return (
                    <div key={key} className={styles.field}>
                      <label className={styles.fieldLabel} htmlFor={key}>
                        {label}
                      </label>
                      <div className={styles.controlWrap}>
                        <select
                          id={key}
                          name={key}
                          value={healthBooleanToSelectValue(draft[key])}
                          disabled={saving}
                          className={`${styles.select} ${
                            draft[key] === null ? styles.controlPlaceholder : ""
                          } ${messages ? styles.inputError : ""}`}
                          aria-invalid={Boolean(messages)}
                          aria-describedby={messages ? `${key}-error` : undefined}
                          onChange={(event) => {
                            updateField(key, selectValueToHealthBoolean(event.target.value));
                          }}
                        >
                          <option value="">Not specified</option>
                          <option value="true">Yes</option>
                          <option value="false">No</option>
                        </select>
                        <span className={styles.chevronIcon} aria-hidden="true">
                          <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                            <path
                              d="M4 6L8 10L12 6"
                              stroke="currentColor"
                              strokeWidth="1.5"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            />
                          </svg>
                        </span>
                      </div>
                      {messages && (
                        <p role="alert" id={`${key}-error`} className={styles.fieldError}>
                          {messages.join(" ")}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>

              <div className={styles.contactStack}>
                {textHealthFields.map(({ key, label, maxLength, rows, placeholder }) => {
                  const messages = errors[key];
                  return (
                    <div key={key} className={styles.field}>
                      <label className={styles.fieldLabel} htmlFor={key}>
                        {label}
                      </label>
                      <textarea
                        id={key}
                        name={key}
                        rows={rows}
                        maxLength={maxLength}
                        placeholder={placeholder}
                        value={draft[key]}
                        disabled={saving}
                        className={`${styles.textarea} ${messages ? styles.inputError : ""}`}
                        aria-invalid={Boolean(messages)}
                        aria-describedby={messages ? `${key}-error` : undefined}
                        onChange={(event) => {
                          updateField(key, event.target.value);
                        }}
                      />
                      {messages && (
                        <p role="alert" id={`${key}-error`} className={styles.fieldError}>
                          {messages.join(" ")}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </section>

          <div className={styles.actions}>
            {hasChanges && (
              <button
                type="button"
                className={styles.secondaryBtn}
                disabled={saving}
                onClick={handleDiscard}
              >
                Cancel
              </button>
            )}
            <button
              type="submit"
              className={styles.primaryBtn}
              disabled={saving}
            >
              {saving ? "Saving…" : "Save changes"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
