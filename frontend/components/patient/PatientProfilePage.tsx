"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  genders, requestPatientProfile, type PatientProfile, type ProfileErrors,
} from "@/lib/api/patients";
import { PatientShell } from "./PatientShell";
import { prepareProfile } from "./profileForm";
import dashboard from "./PatientDashboard.module.css";
import form from "@/components/doctor/DoctorShell.module.css";
import styles from "./PatientProfilePage.module.css";

const fields = [
  { key: "full_name", label: "Full name", type: "text", autoComplete: "name" },
  { key: "gender", label: "Gender", type: "select" },
  { key: "date_of_birth", label: "Date of birth", type: "date", autoComplete: "bday" },
  { key: "age", label: "Age", type: "output" },
  { key: "phone", label: "Phone number", type: "tel", autoComplete: "tel" },
  { key: "city", label: "City", type: "text", autoComplete: "address-level2" },
] as const;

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

function formatHealthBoolean(value: boolean | null): string {
  if (value === true) return "Yes";
  if (value === false) return "No";
  return "Not specified";
}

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
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState("");
  const [errors, setErrors] = useState<ProfileErrors>({});
  const editButton = useRef<HTMLButtonElement>(null);
  const editor = useRef<HTMLFormElement>(null);

  useEffect(() => {
    let active = true;
    void requestPatientProfile().then((result) => {
      if (!active) return;
      if (result.ok) setProfile(result.patient);
      else setError(result.message);
    });
    return () => { active = false; };
  }, [attempt]);

  function closeEditor() {
    setDraft(undefined);
    setError("");
    setErrors({});
    requestAnimationFrame(() => editButton.current?.focus());
  }

  function showErrors(fields: ProfileErrors) {
    setErrors(fields);
    requestAnimationFrame(() => {
      editor.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
    });
  }

  // Match Django's local date. Age always comes from the saved profile.
  const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Karachi" });

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile || !draft || saving) return;
    setError("");
    const { changes, errors } = prepareProfile(profile, draft, today);
    const birthDate = event.currentTarget.querySelector<HTMLInputElement>("#date_of_birth");
    if (birthDate?.validity.badInput) {
      errors.date_of_birth = ["Enter a valid date of birth."];
    }
    if (Object.keys(errors).length) return showErrors(errors);
    if (!Object.keys(changes).length) return closeEditor();

    setSaving(true);
    const result = await requestPatientProfile(changes);
    setSaving(false);
    if (!result.ok) {
      setError(result.message);
      showErrors(result.fields ?? {});
      return;
    }
    setProfile(result.patient);
    onSaved(result.patient.full_name);
    closeEditor();
    setSuccess(true);
  }

  return (
    <div className={dashboard.page}>
      <div className={dashboard.headerRow}>
        <div>
          <p className={dashboard.eyebrow}>Patient workspace</p>
          <h1 className={dashboard.title}>My profile</h1>
          <p className={dashboard.subtitle}>Your personal and contact details.</p>
        </div>
        {profile && !draft && (
          <button ref={editButton} className={dashboard.primaryCta} onClick={() => {
            setSuccess(false);
            setDraft(profile);
          }}>
            Edit profile
          </button>
        )}
      </div>
      {!profile && !error && <p role="status">Loading profile…</p>}
      {success && <p role="status" className={form.successBanner}>Profile saved.</p>}
      {error && (
        <div role="alert" className={dashboard.errorBox}>
          {error}
          {!profile && (
            <button className={dashboard.retryBtn} onClick={() => {
              setError("");
              setAttempt(attempt + 1);
            }}>Retry</button>
          )}
        </div>
      )}
      {profile && !draft && (
        <div className={dashboard.panelCard}>
          <dl className={form.formGrid}>
            {fields.map(({ key, label }) => (
              <div className={form.field} key={key}>
                <dt className={form.fieldLabel}>{label}</dt>
                <dd className={styles.value}>
                  {key === "gender" ? genders[profile.gender] : profile[key] === "" || profile[key] === null
                    ? "Not specified" : profile[key]}
                </dd>
              </div>
            ))}
          </dl>

          <section
            className={styles.sectionDivider}
            aria-labelledby="health-info-view-heading"
          >
            <div className={styles.sectionHeader}>
              <h2 id="health-info-view-heading" className={styles.sectionTitle}>
                Health information
              </h2>
            </div>
            <p className={styles.privacyNote} role="note">
              All health information fields are optional and visible only to you and
              authorized doctors.
            </p>
            <dl className={form.formGrid}>
              {booleanHealthFields.map(({ key, label }) => (
                <div className={form.field} key={key}>
                  <dt className={form.fieldLabel}>{label}</dt>
                  <dd className={styles.value}>{formatHealthBoolean(profile[key])}</dd>
                </div>
              ))}
              {textHealthFields.map(({ key, label }) => (
                <div className={`${form.field} ${form.fieldFull}`} key={key}>
                  <dt className={form.fieldLabel}>{label}</dt>
                  <dd className={`${styles.value} ${styles.multilineValue}`}>
                    {profile[key] ? profile[key] : "Not specified"}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        </div>
      )}
      {profile && draft && (
        <form ref={editor} className={dashboard.panelCard} onSubmit={save} noValidate aria-busy={saving}>
          <div className={form.formGrid}>
            {fields.map((field) => {
              const { key, label } = field;
              if (key === "age") {
                return (
                  <div className={form.field} key={key}>
                    <label className={form.fieldLabel} htmlFor="age">Age</label>
                    <output id="age" htmlFor="date_of_birth" className={styles.value}>
                      {!draft.date_of_birth ? "Not specified" : draft.date_of_birth === profile.date_of_birth
                        ? profile.age : "Calculated when you save"}
                    </output>
                  </div>
                );
              }
              const messages = errors[key];
              const control = {
                id: key, name: key, value: draft[key] ?? "", disabled: saving,
                className: form.input,
                "aria-invalid": Boolean(messages),
                "aria-describedby": messages ? `${key}-error` : undefined,
                onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
                  const value = event.target.value;
                  setDraft({ ...draft, [key]: key === "date_of_birth" && !value ? null : value });
                  setErrors({ ...errors, [key]: undefined });
                  setError("");
                },
              };
              return (
                <div key={key} className={form.field}>
                  <label className={form.fieldLabel} htmlFor={key}>{label}</label>
                  {field.type === "select" ? (
                    <select {...control}>
                      {Object.entries(genders).map(([value, text]) => (
                        <option key={value} value={value}>{text}</option>
                      ))}
                    </select>
                  ) : (
                    <input {...control} type={field.type} autoComplete={field.autoComplete}
                      autoFocus={key === "full_name"} max={key === "date_of_birth" ? today : undefined} />
                  )}
                  {messages && (
                    <p role="alert" id={`${key}-error`} className={styles.fieldError}>{messages.join(" ")}</p>
                  )}
                </div>
              );
            })}
          </div>

          <section
            className={styles.sectionDivider}
            aria-labelledby="health-info-edit-heading"
          >
            <div className={styles.sectionHeader}>
              <h2 id="health-info-edit-heading" className={styles.sectionTitle}>
                Health information
              </h2>
            </div>
            <p className={styles.privacyNote} role="note">
              All fields below are optional and visible only to you and authorized
              doctors.
            </p>
            <div className={form.formGrid}>
              {booleanHealthFields.map(({ key, label }) => {
                const messages = errors[key];
                return (
                  <div key={key} className={form.field}>
                    <label className={form.fieldLabel} htmlFor={key}>{label}</label>
                    <select
                      id={key}
                      name={key}
                      value={healthBooleanToSelectValue(draft[key])}
                      disabled={saving}
                      className={form.input}
                      aria-invalid={Boolean(messages)}
                      aria-describedby={messages ? `${key}-error` : undefined}
                      onChange={(event) => {
                        setDraft({
                          ...draft,
                          [key]: selectValueToHealthBoolean(event.target.value),
                        });
                        setErrors({ ...errors, [key]: undefined });
                        setError("");
                      }}
                    >
                      <option value="">Not specified</option>
                      <option value="true">Yes</option>
                      <option value="false">No</option>
                    </select>
                    {messages && (
                      <p role="alert" id={`${key}-error`} className={styles.fieldError}>
                        {messages.join(" ")}
                      </p>
                    )}
                  </div>
                );
              })}

              {textHealthFields.map(({ key, label, maxLength, rows, placeholder }) => {
                const messages = errors[key];
                return (
                  <div key={key} className={`${form.field} ${form.fieldFull}`}>
                    <label className={form.fieldLabel} htmlFor={key}>{label}</label>
                    <textarea
                      id={key}
                      name={key}
                      rows={rows}
                      maxLength={maxLength}
                      placeholder={placeholder}
                      value={draft[key]}
                      disabled={saving}
                      className={form.textarea}
                      aria-invalid={Boolean(messages)}
                      aria-describedby={messages ? `${key}-error` : undefined}
                      onChange={(event) => {
                        setDraft({ ...draft, [key]: event.target.value });
                        setErrors({ ...errors, [key]: undefined });
                        setError("");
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
          </section>

          <div className={styles.actions}>
            <button type="button" className={form.secondaryBtn} disabled={saving} onClick={closeEditor}>
              Cancel
            </button>
            <button type="submit" className={dashboard.primaryCta} disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
