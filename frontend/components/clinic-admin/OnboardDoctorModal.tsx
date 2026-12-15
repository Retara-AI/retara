"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  createClinicDoctor,
  type ClinicDoctorRecord,
} from "@/lib/api/clinic";
import styles from "./ClinicAdminShell.module.css";

interface OnboardDoctorModalProps {
  onClose: () => void;
  onCreated: (doctor: ClinicDoctorRecord, message: string) => void;
}

const SPECIALTY_OPTIONS = [
  "General Ophthalmology",
  "Retina Specialist",
  "Vitreoretinal Surgery",
  "Glaucoma Specialist",
  "Pediatric Ophthalmology",
  "Cornea & External Disease",
  "Oculoplastics",
  "Neuro-Ophthalmology",
] as const;

interface FieldErrors {
  full_name?: string;
  email?: string;
  username?: string;
  specialty?: string;
  license_number?: string;
}

function suggestUsername(email: string, fullName: string): string {
  const emailLocal = email.trim().split("@")[0] ?? "";
  const source = emailLocal || fullName.trim().replace(/^dr\.?\s+/i, "");
  const sanitized = source
    .toLowerCase()
    .replace(/[^a-z0-9._-]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return sanitized.slice(0, 150);
}

function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

export function OnboardDoctorModal({
  onClose,
  onCreated,
}: OnboardDoctorModalProps) {
  const router = useRouter();
  const panelRef = useRef<HTMLDivElement>(null);
  const fullNameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const usernameRef = useRef<HTMLInputElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [usernameEdited, setUsernameEdited] = useState(false);
  const [specialty, setSpecialty] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");

  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Manage focus when modal mounts/unmounts
  useEffect(() => {
    previousFocusRef.current = document.activeElement as HTMLElement | null;

    const frame = window.requestAnimationFrame(() => {
      fullNameRef.current?.focus();
    });

    return () => {
      window.cancelAnimationFrame(frame);
      previousFocusRef.current?.focus();
    };
  }, []);

  // Escape to close & focus trap inside modal
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        if (!submitting) {
          e.preventDefault();
          onClose();
        }
        return;
      }

      if (e.key === "Tab" && panelRef.current) {
        const focusable = Array.from(
          panelRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        );
        if (focusable.length === 0) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];

        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [submitting, onClose]);

  function handleFullNameChange(value: string) {
    setFullName(value);
    if (!usernameEdited) {
      setUsername(suggestUsername(email, value));
    }
    if (fieldErrors.full_name) {
      setFieldErrors((prev) => ({ ...prev, full_name: undefined }));
    }
  }

  function handleEmailChange(value: string) {
    setEmail(value);
    if (!usernameEdited) {
      setUsername(suggestUsername(value, fullName));
    }
    if (fieldErrors.email) {
      setFieldErrors((prev) => ({ ...prev, email: undefined }));
    }
  }

  function handleUsernameChange(value: string) {
    setUsername(value);
    setUsernameEdited(value.trim().length > 0);
    if (fieldErrors.username) {
      setFieldErrors((prev) => ({ ...prev, username: undefined }));
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim().toLowerCase();
    const trimmedUsername = username.trim();
    const trimmedLicense = licenseNumber.trim();

    const nextErrors: FieldErrors = {};

    if (!trimmedName) {
      nextErrors.full_name = "Full name is required.";
    }

    if (!trimmedEmail) {
      nextErrors.email = "Work email is required.";
    } else if (!isValidEmail(trimmedEmail)) {
      nextErrors.email = "Enter a valid work email address.";
    }

    if (!trimmedUsername) {
      nextErrors.username = "Username is required.";
    } else if (!/^[\w.@+-]+$/.test(trimmedUsername)) {
      nextErrors.username =
        "Username may contain only letters, digits, and @ / . / + / - / _ characters.";
    }

    if (Object.keys(nextErrors).length > 0) {
      setFieldErrors(nextErrors);
      setFormError(null);
      if (nextErrors.full_name) {
        fullNameRef.current?.focus();
      } else if (nextErrors.email) {
        emailRef.current?.focus();
      } else if (nextErrors.username) {
        usernameRef.current?.focus();
      }
      return;
    }

    setFieldErrors({});
    setFormError(null);
    setSubmitting(true);

    const result = await createClinicDoctor({
      full_name: trimmedName,
      email: trimmedEmail,
      username: trimmedUsername,
      specialty,
      license_number: trimmedLicense,
    });

    setSubmitting(false);

    if (result.ok) {
      onCreated(
        result.doctor,
        `Doctor account created for ${result.doctor.full_name || result.user.username}. Temporary login credentials were emailed to ${result.user.email}.`
      );
      return;
    }

    if (result.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    if (result.error.code === "email_taken") {
      setFieldErrors({ email: result.error.message });
      setFormError(result.error.message);
      emailRef.current?.focus();
      return;
    }

    if (result.error.code === "username_taken") {
      setFieldErrors({ username: result.error.message });
      setFormError(result.error.message);
      usernameRef.current?.focus();
      return;
    }

    if (result.error.fields) {
      setFieldErrors({
        full_name: result.error.fields.full_name,
        email: result.error.fields.email,
        username: result.error.fields.username,
        specialty: result.error.fields.specialty,
        license_number: result.error.fields.license_number,
      });
    }

    setFormError(result.error.message);
  }

  return (
    <div
      className={styles.modalBackdrop}
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboard-doctor-title"
      aria-describedby="onboard-doctor-subtitle"
      onClick={(e) => {
        if (e.target === e.currentTarget && !submitting) {
          onClose();
        }
      }}
    >
      <div ref={panelRef} className={styles.modalPanel}>
        <div className={styles.modalHeader}>
          <div>
            <h2 id="onboard-doctor-title" className={styles.modalTitle}>
              Onboard a doctor
            </h2>
            <p id="onboard-doctor-subtitle" className={styles.modalSubtitle}>
              Invite a specialist to your clinic workspace.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              if (!submitting) onClose();
            }}
            disabled={submitting}
            aria-label="Close modal"
            className={styles.closeBtn}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path
                d="M3.5 3.5L12.5 12.5M12.5 3.5L3.5 12.5"
                stroke="currentColor"
                strokeWidth="1.6"
                strokeLinecap="round"
              />
            </svg>
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className={styles.form} noValidate>
          {formError && (
            <div role="alert" className={styles.errorAlert}>
              {formError}
            </div>
          )}

          <div className={styles.field}>
            <label htmlFor="doctor-full-name" className={styles.fieldLabel}>
              Full name <span aria-hidden="true">*</span>
            </label>
            <input
              ref={fullNameRef}
              id="doctor-full-name"
              name="full_name"
              type="text"
              required
              maxLength={150}
              value={fullName}
              onChange={(e) => handleFullNameChange(e.target.value)}
              disabled={submitting}
              placeholder="Dr. Ayesha Malik"
              aria-invalid={Boolean(fieldErrors.full_name)}
              aria-describedby={
                fieldErrors.full_name ? "doctor-full-name-error" : undefined
              }
              className={`${styles.input} ${
                fieldErrors.full_name ? styles.inputError : ""
              }`}
            />
            {fieldErrors.full_name && (
              <span id="doctor-full-name-error" role="alert" className={styles.fieldError}>
                {fieldErrors.full_name}
              </span>
            )}
          </div>

          <div className={styles.field}>
            <label htmlFor="doctor-email" className={styles.fieldLabel}>
              Work email <span aria-hidden="true">*</span>
            </label>
            <input
              ref={emailRef}
              id="doctor-email"
              name="email"
              type="email"
              required
              maxLength={254}
              value={email}
              onChange={(e) => handleEmailChange(e.target.value)}
              disabled={submitting}
              placeholder="dr.ayesha@clinic.local"
              aria-invalid={Boolean(fieldErrors.email)}
              aria-describedby={fieldErrors.email ? "doctor-email-error" : undefined}
              className={`${styles.input} ${
                fieldErrors.email ? styles.inputError : ""
              }`}
            />
            {fieldErrors.email && (
              <span id="doctor-email-error" role="alert" className={styles.fieldError}>
                {fieldErrors.email}
              </span>
            )}
          </div>

          <div className={styles.field}>
            <label htmlFor="doctor-username" className={styles.fieldLabel}>
              Username <span aria-hidden="true">*</span>
            </label>
            <input
              ref={usernameRef}
              id="doctor-username"
              name="username"
              type="text"
              required
              maxLength={150}
              value={username}
              onChange={(e) => handleUsernameChange(e.target.value)}
              disabled={submitting}
              placeholder="dr_ayesha_malik"
              aria-invalid={Boolean(fieldErrors.username)}
              aria-describedby={
                fieldErrors.username
                  ? "doctor-username-error"
                  : "doctor-username-hint"
              }
              className={`${styles.input} ${
                fieldErrors.username ? styles.inputError : ""
              }`}
            />
            <span id="doctor-username-hint" className={styles.fieldHint}>
              Required for sign-in; auto-suggested from work email and editable.
            </span>
            {fieldErrors.username && (
              <span id="doctor-username-error" role="alert" className={styles.fieldError}>
                {fieldErrors.username}
              </span>
            )}
          </div>

          <div className={styles.field}>
            <label htmlFor="doctor-specialty" className={styles.fieldLabel}>
              Specialty
            </label>
            <select
              id="doctor-specialty"
              name="specialty"
              value={specialty}
              onChange={(e) => {
                setSpecialty(e.target.value);
                if (fieldErrors.specialty) {
                  setFieldErrors((prev) => ({ ...prev, specialty: undefined }));
                }
              }}
              disabled={submitting}
              aria-invalid={Boolean(fieldErrors.specialty)}
              aria-describedby={
                fieldErrors.specialty ? "doctor-specialty-error" : undefined
              }
              className={`${styles.select} ${
                fieldErrors.specialty ? styles.inputError : ""
              }`}
            >
              <option value="">Select a specialty (optional)</option>
              {SPECIALTY_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
            {fieldErrors.specialty && (
              <span id="doctor-specialty-error" role="alert" className={styles.fieldError}>
                {fieldErrors.specialty}
              </span>
            )}
          </div>

          <div className={styles.field}>
            <label htmlFor="doctor-license" className={styles.fieldLabel}>
              Medical registration number
            </label>
            <input
              id="doctor-license"
              name="license_number"
              type="text"
              maxLength={60}
              value={licenseNumber}
              onChange={(e) => {
                setLicenseNumber(e.target.value);
                if (fieldErrors.license_number) {
                  setFieldErrors((prev) => ({ ...prev, license_number: undefined }));
                }
              }}
              disabled={submitting}
              placeholder="PMDC-77889"
              aria-invalid={Boolean(fieldErrors.license_number)}
              aria-describedby={
                fieldErrors.license_number ? "doctor-license-error" : undefined
              }
              className={`${styles.input} ${
                fieldErrors.license_number ? styles.inputError : ""
              }`}
            />
            {fieldErrors.license_number && (
              <span id="doctor-license-error" role="alert" className={styles.fieldError}>
                {fieldErrors.license_number}
              </span>
            )}
          </div>

          <div className={styles.calloutBox}>
            <p className={styles.calloutTitle}>
              Secure access with temporary credentials
            </p>
            <p className={styles.calloutCopy}>
              Retara will generate a temporary password and email it directly to
              the doctor. A password change is required on first login.
            </p>
          </div>

          <div className={styles.modalFooter}>
            <button
              type="button"
              onClick={() => {
                if (!submitting) onClose();
              }}
              disabled={submitting}
              className={styles.secondaryBtn}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              aria-busy={submitting}
              className={styles.primaryBtn}
            >
              {submitting ? "Sending invitation..." : "Send invitation"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
