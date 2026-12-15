"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  listClinicDoctors,
  type ClinicDoctorRecord,
  type ClinicDoctorsSummary,
  type ClinicInfo,
} from "@/lib/api/clinic";
import { ClinicAdminShell } from "./ClinicAdminShell";
import styles from "./ClinicAdminShell.module.css";

function formatCount(value: number): string {
  return String(value).padStart(2, "0");
}

function getStatusBadge(doctor: ClinicDoctorRecord): {
  label: string;
  className: string;
} {
  if (!doctor.is_active || !doctor.user_is_active) {
    return { label: "Inactive", className: styles.statusInactive };
  }
  if (doctor.must_change_password) {
    return { label: "Pending password change", className: styles.statusPending };
  }
  return { label: "Active", className: styles.statusActive };
}

export function ClinicOverview() {
  const router = useRouter();
  const [clinic, setClinic] = useState<ClinicInfo | null>(null);
  const [summary, setSummary] = useState<ClinicDoctorsSummary | null>(null);
  const [doctors, setDoctors] = useState<ClinicDoctorRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);

    const res = await listClinicDoctors({ page: 1 });
    if (res.ok) {
      setClinic(res.clinic);
      setSummary(res.summary);
      setDoctors(res.results);
      setLoading(false);
      return;
    }

    if (res.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    // Clear stale counts on API failure
    setSummary(null);
    setDoctors([]);
    setErrorMessage(res.error.message);
    setLoading(false);
  }, [router]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadOverview();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadOverview]);

  const clinicHeading = clinic?.name
    ? `${clinic.name.toUpperCase()} · CLINIC ADMIN`
    : "CLINIC WORKSPACE · CLINIC ADMIN";

  return (
    <ClinicAdminShell breadcrumb="Dashboard" clinicName={clinic?.name}>
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>{clinicHeading}</p>
          <h1 className={styles.pageTitle}>Your clinic at a glance</h1>
          <p className={styles.pageSubtitle}>
            A connected view of your team, appointments, and patient care.
          </p>
        </div>

        <Link href="/clinic-admin/doctors" className={styles.primaryBtn}>
          Manage doctors &rarr;
        </Link>
      </div>

      {errorMessage && (
        <div role="alert" className={styles.errorBanner}>
          <span>{errorMessage}</span>
          <button
            type="button"
            onClick={() => void loadOverview()}
            className={styles.retryBtn}
          >
            Retry
          </button>
        </div>
      )}

      <section className={styles.kpiGrid} aria-label="Clinic summary metrics">
        <article className={styles.card}>
          <p className={styles.kpiLabel}>Appointments today</p>
          <p className={styles.kpiValuePlanned}>Planned</p>
          <p className={styles.kpiCaptionMuted}>Available in Sprint 2 scheduling</p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Active doctors</p>
          <p className={styles.kpiValue}>
            {loading || !summary ? "—" : formatCount(summary.active_accounts)}
          </p>
          <p className={summary ? styles.kpiCaption : styles.kpiCaptionMuted}>
            {summary
              ? `${summary.total_doctors} total in clinic roster`
              : loading
                ? "Loading roster..."
                : "Unavailable"}
          </p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Pending password change</p>
          <p className={styles.kpiValue}>
            {loading || !summary
              ? "—"
              : formatCount(summary.pending_password_change)}
          </p>
          <p className={styles.kpiCaptionMuted}>
            {summary
              ? "First-login password change required"
              : loading
                ? "Loading roster..."
                : "Unavailable"}
          </p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Slot utilization</p>
          <p className={styles.kpiValuePlanned}>Planned</p>
          <p className={styles.kpiCaptionMuted}>Available after Sprint 2 booking</p>
        </article>
      </section>

      <div className={styles.overviewSplit}>
        <section className={styles.card} aria-label="Weekly appointments">
          <div className={styles.cardHeader}>
            <h2 className={styles.cardTitle}>Appointments this week</h2>
            <span className={styles.soonChip}>Sprint 2</span>
          </div>
          <div className={styles.plannedBox}>
            <p className={styles.plannedTitle}>Appointment scheduling not yet active</p>
            <p className={styles.plannedCopy}>
              Weekly appointment counts and clinic slot utilization will appear here
              once Sprint 2 appointment booking endpoints are implemented.
            </p>
          </div>
        </section>

        <section className={styles.card} aria-label="Clinical team">
          <div className={styles.cardHeader}>
            <h2 className={styles.cardTitle}>Clinical team</h2>
            <Link href="/clinic-admin/doctors" className={styles.cardLink}>
              View all doctors &rarr;
            </Link>
          </div>

          {loading ? (
            <p className={styles.plannedCopy}>Loading clinic doctors...</p>
          ) : errorMessage ? (
            <p className={styles.plannedCopy}>Unable to load doctors right now.</p>
          ) : doctors.length === 0 ? (
            <div className={styles.plannedBox}>
              <p className={styles.plannedTitle}>No doctors onboarded yet</p>
              <p className={styles.plannedCopy}>
                Open the Doctors workspace to invite your first specialist.
              </p>
            </div>
          ) : (
            <div className={styles.teamList}>
              {doctors.slice(0, 5).map((doctor) => {
                const badge = getStatusBadge(doctor);
                return (
                  <div key={doctor.id} className={styles.teamRow}>
                    <div>
                      <p className={styles.teamName}>
                        {doctor.full_name || doctor.username}
                      </p>
                      <p className={styles.teamMeta}>
                        {doctor.specialty || "Specialty not set"}
                      </p>
                    </div>
                    <span className={badge.className}>{badge.label}</span>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>

      <section className={styles.card} aria-label="Upcoming appointments">
        <div className={styles.cardHeader}>
          <h2 className={styles.cardTitle}>Coming up next</h2>
          <span className={styles.soonChip}>Sprint 2</span>
        </div>
        <div className={styles.plannedBox}>
          <p className={styles.plannedTitle}>No upcoming appointment feed yet</p>
          <p className={styles.plannedCopy}>
            Live patient check-ins and scheduled consultations will appear here in Sprint 2.
          </p>
        </div>
      </section>
    </ClinicAdminShell>
  );
}
