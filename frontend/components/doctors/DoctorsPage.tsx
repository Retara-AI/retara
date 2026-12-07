"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import { AuthField } from "@/components/auth/AuthField";
import { WorkspaceShell } from "@/components/workspace/WorkspaceShell";
import { formatRoleLabel } from "@/lib/api/auth";
import {
  createDoctor,
  listClinicDoctors,
  type ClinicDoctorResult,
  type Paginated,
} from "@/lib/api/directory";
import { useSession } from "@/lib/useSession";
import styles from "./DoctorsPage.module.css";

const EMPTY_FORM = {
  username: "",
  email: "",
  first_name: "",
  last_name: "",
  specialty: "",
};

const DISCLAIMER =
  "Preliminary screening only. Retara never provides a medical diagnosis, " +
  "prescription, or dose. Always consult a qualified eye-care specialist.";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function DoctorsPage() {
  const prefersReducedMotion = useReducedMotion();
  const { user, loading, loggingOut, logout } = useSession();

  const [doctors, setDoctors] = useState<Paginated<ClinicDoctorResult> | null>(
    null
  );
  const [fetching, setFetching] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [refreshKey, setRefreshKey] = useState(0);

  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isClinicAdmin = user?.role === "clinic_admin";

  useEffect(() => {
    if (!isClinicAdmin) return;
    let active = true;

    async function runLoad() {
      const result = await listClinicDoctors({ page });
      if (!active) return;
      if (result.ok) {
        setDoctors(result.data);
        setFetchError(null);
      } else {
        setFetchError(result.error.message);
      }
      setFetching(false);
    }

    void runLoad();

    return () => {
      active = false;
    };
  }, [isClinicAdmin, page, refreshKey]);

  function refreshList() {
    setFetching(true);
    setFetchError(null);
    setPage(1);
    setRefreshKey((key) => key + 1);
  }

  function goToPage(nextPage: number) {
    setFetching(true);
    setFetchError(null);
    setPage(nextPage);
  }

  function handleRetry() {
    setFetching(true);
    setFetchError(null);
    setRefreshKey((key) => key + 1);
  }

  function validateForm(): boolean {
    const errors: Record<string, string> = {};
    if (!form.username.trim()) errors.username = "Username is required.";
    if (!form.email.trim()) {
      errors.email = "Email is required.";
    } else if (!EMAIL_PATTERN.test(form.email.trim())) {
      errors.email = "Enter a valid email address.";
    }
    if (!form.first_name.trim()) errors.first_name = "First name is required.";
    if (!form.last_name.trim()) errors.last_name = "Last name is required.";
    if (!form.specialty.trim()) errors.specialty = "Specialty is required.";

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setSuccessMessage(null);

    if (!validateForm()) return;

    setSubmitting(true);
    const result = await createDoctor({
      username: form.username.trim(),
      email: form.email.trim(),
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      specialty: form.specialty.trim(),
    });
    setSubmitting(false);

    if (result.ok) {
      setSuccessMessage(result.message);
      setForm(EMPTY_FORM);
      setFieldErrors({});
      refreshList();
      return;
    }

    setFormError(result.error.message);
  }

  function updateField(key: keyof typeof EMPTY_FORM, value: string) {
    setForm((previous) => ({ ...previous, [key]: value }));
    setFieldErrors((previous) => {
      if (!previous[key]) return previous;
      const next = { ...previous };
      delete next[key];
      return next;
    });
  }

  const total = doctors?.count ?? 0;
  const items = doctors?.results ?? [];
  const hasPrevious = Boolean(doctors?.previous);
  const hasNext = Boolean(doctors?.next);

  let content: ReactNode;

  if (loading) {
    content = (
      <div className={styles.card} aria-busy="true" aria-label="Loading doctors">
        <div className={`${styles.skeletonBar} ${styles.skeletonTitle}`} />
        <div className={`${styles.skeletonBar} ${styles.skeletonCopy}`} />
      </div>
    );
  } else if (!user) {
    content = null;
  } else if (!isClinicAdmin) {
    content = (
      <div className={styles.card}>
        <p className={styles.eyebrow}>Doctors</p>
        <h1 className={styles.title}>Manage doctors</h1>
        <div role="alert" className={styles.errorBox}>
          <span>
            This page is only available to Clinic Administrators. You are
            signed in as {formatRoleLabel(user.role)}.
          </span>
        </div>
        <p className={styles.disclaimer}>{DISCLAIMER}</p>
      </div>
    );
  } else {
    content = (
      <m.section
        initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
        animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
        transition={{ duration: 0.24, ease: "easeOut" }}
        className={styles.card}
        aria-live="polite"
      >
        <div className={styles.cardHeader}>
          <div>
            <p className={styles.eyebrow}>Doctors</p>
            <h1 className={styles.title}>Manage doctors</h1>
            <p className={styles.copy}>
              Create and review doctor accounts for your clinic. New doctors
              receive their initial credentials by email.
            </p>
          </div>
          <button
            type="button"
            className={styles.addBtn}
            onClick={() => {
              setShowForm((previous) => !previous);
              setFormError(null);
              setSuccessMessage(null);
            }}
            aria-expanded={showForm}
          >
            {showForm ? "Cancel" : "Add doctor"}
          </button>
        </div>

        {successMessage && (
          <div role="status" className={styles.successBox}>
            <span>{successMessage}</span>
          </div>
        )}

        {showForm && (
          <form className={styles.form} onSubmit={handleSubmit} noValidate>
            <div className={styles.fieldRow}>
              <div className={styles.field}>
                <AuthField
                  id="doctor-username"
                  name="username"
                  label="Username"
                  value={form.username}
                  onChange={(value) => updateField("username", value)}
                  placeholder="e.g. dr_nadia"
                  autoComplete="off"
                  error={fieldErrors.username}
                />
              </div>
              <div className={styles.field}>
                <AuthField
                  id="doctor-email"
                  name="email"
                  type="email"
                  label="Email"
                  value={form.email}
                  onChange={(value) => updateField("email", value)}
                  placeholder="doctor@clinic.com"
                  autoComplete="email"
                  error={fieldErrors.email}
                />
              </div>
            </div>

            <div className={styles.fieldRow}>
              <div className={styles.field}>
                <AuthField
                  id="doctor-first-name"
                  name="first_name"
                  label="First name"
                  value={form.first_name}
                  onChange={(value) => updateField("first_name", value)}
                  placeholder="e.g. Nadia"
                  autoComplete="given-name"
                  error={fieldErrors.first_name}
                />
              </div>
              <div className={styles.field}>
                <AuthField
                  id="doctor-last-name"
                  name="last_name"
                  label="Last name"
                  value={form.last_name}
                  onChange={(value) => updateField("last_name", value)}
                  placeholder="e.g. Sheraz"
                  autoComplete="family-name"
                  error={fieldErrors.last_name}
                />
              </div>
            </div>

            <div className={styles.fieldRow}>
              <div className={styles.field}>
                <AuthField
                  id="doctor-specialty"
                  name="specialty"
                  label="Specialty"
                  value={form.specialty}
                  onChange={(value) => updateField("specialty", value)}
                  placeholder="e.g. Cataract Surgery"
                  autoComplete="off"
                  error={fieldErrors.specialty}
                />
              </div>
            </div>

            {formError && (
              <div role="alert" className={styles.errorBox}>
                <span>{formError}</span>
              </div>
            )}

            <button
              type="submit"
              className={styles.submitBtn}
              disabled={submitting}
              aria-busy={submitting}
            >
              {submitting ? "Creating account..." : "Create doctor account"}
            </button>
          </form>
        )}

        {fetchError ? (
          <div role="alert" className={styles.errorBox}>
            <span>{fetchError}</span>
            <button
              type="button"
              className={styles.retryBtn}
              onClick={handleRetry}
            >
              Try again
            </button>
          </div>
        ) : (
          <>
            <p className={styles.resultCount} aria-live="polite">
              {fetching
                ? "Loading doctors..."
                : `${total} ${total === 1 ? "doctor" : "doctors"} in your clinic`}
            </p>

            {fetching ? (
              <div className={styles.tableWrap} aria-busy="true">
                <div className={`${styles.skeletonBar} ${styles.skeletonRow}`} />
                <div className={`${styles.skeletonBar} ${styles.skeletonRow}`} />
              </div>
            ) : items.length === 0 ? (
              <div className={styles.emptyState}>
                <p className={styles.emptyTitle}>No doctors yet</p>
                <p className={styles.emptyCopy}>
                  Create the first doctor account for your clinic. Their initial
                  credentials will be emailed to them.
                </p>
              </div>
            ) : (
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th scope="col">Name</th>
                      <th scope="col">Specialty</th>
                      <th scope="col">Email</th>
                      <th scope="col">Username</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((doctor) => (
                      <tr key={doctor.id}>
                        <td data-label="Name">
                          <span className={styles.doctorName}>
                            {doctor.full_name}
                          </span>
                        </td>
                        <td data-label="Specialty">{doctor.specialty}</td>
                        <td data-label="Email">{doctor.email}</td>
                        <td data-label="Username">{doctor.username}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {!fetching && total > 0 && (
              <nav className={styles.pagination} aria-label="Doctor list pages">
                <button
                  type="button"
                  className={styles.pageBtn}
                  onClick={() => goToPage(Math.max(1, page - 1))}
                  disabled={!hasPrevious}
                >
                  Previous
                </button>
                <span className={styles.pageLabel}>Page {page}</span>
                <button
                  type="button"
                  className={styles.pageBtn}
                  onClick={() => goToPage(page + 1)}
                  disabled={!hasNext}
                >
                  Next
                </button>
              </nav>
            )}
          </>
        )}

        <p className={styles.disclaimer}>{DISCLAIMER}</p>
      </m.section>
    );
  }

  return (
    <LazyMotion features={domAnimation} strict>
      <WorkspaceShell
        breadcrumb="Doctors"
        user={user}
        loading={loading}
        onLogout={() => void logout()}
        loggingOut={loggingOut}
      >
        {content}
      </WorkspaceShell>
    </LazyMotion>
  );
}
