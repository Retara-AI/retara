"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { getMe, type AuthUser } from "@/lib/api/auth";
import {
  getPatientScreeningSummary,
  type PatientScreeningSummary,
} from "@/lib/api/screening";
import { PatientShell } from "@/components/patient/PatientShell";
import { MedicalDisclaimer } from "@/components/common/MedicalDisclaimer";
import styles from "./PatientDashboard.module.css";

function formatModalityLabel(label: string | null): string {
  if (label === "fundus") return "Fundus";
  if (label === "front_eye") return "Front-eye";
  if (label === "not_eye") return "Not an eye image";
  return "Pending";
}

function formatDate(iso: string | null): string {
  if (!iso) return "Just now";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "Recent";
  return d.toLocaleDateString(undefined, {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function PatientDashboard() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [summary, setSummary] = useState<PatientScreeningSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [plannedNotice, setPlannedNotice] = useState<string | null>(null);

  const fetchDashboardData = useCallback(async () => {
    const [meRes, summaryRes] = await Promise.all([
      getMe({ redirectOn401: true }),
      getPatientScreeningSummary(),
    ]);
    return { meRes, summaryRes };
  }, []);

  const handleRetry = useCallback(async () => {
    setLoading(true);
    setError(null);
    const { meRes, summaryRes } = await fetchDashboardData();
    if (meRes.ok) {
      setUser(meRes.user);
    }
    if (summaryRes.ok) {
      setSummary(summaryRes.data);
    } else {
      setError(summaryRes.message);
    }
    setLoading(false);
  }, [fetchDashboardData]);

  useEffect(() => {
    let active = true;
    void fetchDashboardData().then(({ meRes, summaryRes }) => {
      if (!active) return;
      if (meRes.ok) {
        setUser(meRes.user);
      }
      if (summaryRes.ok) {
        setSummary(summaryRes.data);
      } else {
        setError(summaryRes.message);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [fetchDashboardData]);

  const firstName =
    (user?.full_name?.trim() || user?.username || "there").split(/\s+/)[0];
  const latestScan = summary?.recent_scans[0] ?? null;

  return (
    <PatientShell breadcrumb="Dashboard">
      <div className={styles.page}>
        <div className={styles.headerRow}>
          <div>
            <p className={styles.eyebrow}>PATIENT WORKSPACE</p>
            <h1 className={styles.title}>Good day, {firstName}</h1>
            <p className={styles.subtitle}>
              A clearer view of your eye health, all in one place.
            </p>
          </div>
          <Link href="/dashboard/patient/screening" className={styles.primaryCta}>
            <span aria-hidden="true">+</span>
            <span>New screening</span>
          </Link>
        </div>

        {error && (
          <div className={styles.errorBox} role="alert">
            <span>{error}</span>
            <button
              type="button"
              onClick={() => void handleRetry()}
              className={styles.retryBtn}
            >
              Retry
            </button>
          </div>
        )}

        {plannedNotice && (
          <div className={styles.noticeBanner} role="status">
            {plannedNotice}
          </div>
        )}

        <section className={styles.heroCard} aria-label="Screening overview">
          <div className={styles.heroBody}>
            <p className={styles.heroEyebrow}>YOUR EYE HEALTH, IN FOCUS</p>
            <h2 className={styles.heroTitle}>Small check-ins. Lasting clarity.</h2>
            <p className={styles.heroCopy}>
              {latestScan
                ? `Your latest scan (${formatModalityLabel(latestScan.validation_label)}, ${latestScan.validation_status}) is recorded. Image quality validation and disease analysis are separate pending stages.`
                : "Upload a fundus or front-eye image to run modality validation and prepare your scan for upcoming screening."}
            </p>
            <Link href="/dashboard/patient/screening" className={styles.primaryCta}>
              <span>{latestScan ? "Upload another scan" : "Start eye screening"}</span>
              <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={styles.heroVisual} aria-hidden="true">
            <div className={styles.heroOrb} />
          </div>
        </section>

        <section className={styles.kpiGrid} aria-label="Patient metrics">
          <div className={styles.kpiCard}>
            <p className={styles.kpiLabel}>Total scans uploaded</p>
            <p className={styles.kpiValue}>
              {loading ? "—" : String(summary?.total_scans ?? 0).padStart(2, "0")}
            </p>
            <p className={styles.kpiCaption}>
              {loading
                ? "Loading scan history..."
                : `${summary?.accepted_scans ?? 0} accepted · ${summary?.rejected_scans ?? 0} rejected`}
            </p>
          </div>

          <div className={styles.kpiCard}>
            <p className={styles.kpiLabel}>Latest modality check</p>
            <p className={styles.kpiValue}>
              {loading
                ? "—"
                : latestScan
                  ? formatModalityLabel(latestScan.validation_label)
                  : "None yet"}
            </p>
            <p className={`${styles.kpiCaption} ${styles.kpiCaptionAccent}`}>
              {latestScan
                ? "Quality & disease grading pending"
                : "Upload an eye scan to begin"}
            </p>
          </div>

          <div className={styles.kpiCard}>
            <p className={styles.kpiLabel}>Next appointment</p>
            <p className={styles.kpiValue}>Sprint 2</p>
            <p className={styles.kpiCaption}>
              Doctor booking opens in Sprint 2
            </p>
          </div>
        </section>

        <section aria-label="Quick actions">
          <h2 className={styles.sectionHeading} style={{ marginBottom: "12px" }}>
            Your care, one step away
          </h2>
          <div className={styles.actionsGrid}>
            <Link href="/dashboard/patient/screening" className={styles.actionCard}>
              <div className={styles.actionTop}>
                <span className={styles.actionTitleWrap}>Start an eye screening</span>
                <span aria-hidden="true">↗</span>
              </div>
              <span className={styles.actionSub}>
                Upload a fundus or front-eye image for validation
              </span>
            </Link>

            <Link href="/dashboard/patient/doctors" className={styles.actionCard}>
              <div className={styles.actionTop}>
                <span className={styles.actionTitleWrap}>Find an eye specialist</span>
                <span aria-hidden="true">↗</span>
              </div>
              <span className={styles.actionSub}>
                Browse verified clinics and ophthalmologists
              </span>
            </Link>

            <button
              type="button"
              onClick={() =>
                setPlannedNotice(
                  "AI assistant is scheduled for Sprint 2 and is not available yet."
                )
              }
              className={styles.actionCard}
            >
              <div className={styles.actionTop}>
                <span className={styles.actionTitleWrap}>Ask your AI assistant</span>
                <span aria-hidden="true">↗</span>
              </div>
              <span className={styles.actionSub}>
                Scheduled for Sprint 2 (answers grounded in medical sources)
              </span>
            </button>
          </div>
        </section>

        <section className={styles.bottomGrid} aria-label="Recent activity">
          <div className={styles.panelCard}>
            <div className={styles.panelHeader}>
              <h2 className={styles.panelTitle}>Recent scan validations</h2>
              <span className={styles.badgeNeutral}>
                {summary?.total_scans ?? 0} total
              </span>
            </div>

            {summary && summary.recent_scans.length > 0 ? (
              <ul className={styles.scanList}>
                {summary.recent_scans.map((scan) => (
                  <li key={scan.id} className={styles.scanRow}>
                    <div className={styles.scanMeta}>
                      <span className={styles.scanTitle}>
                        Scan #{scan.id} · {formatModalityLabel(scan.validation_label)}
                      </span>
                      <span className={styles.scanSub}>
                        {scan.eye_side.toUpperCase()} eye · {formatDate(scan.uploaded_at)} ·{" "}
                        {scan.routing_destination
                          ? `Routing: ${scan.routing_destination} (${scan.routing_status ?? "logged"})`
                          : "Quality check pending"}
                      </span>
                    </div>
                    <span
                      className={
                        scan.validation_status === "accepted"
                          ? styles.badgeSuccess
                          : styles.badgeRejected
                      }
                    >
                      {scan.validation_status}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className={styles.actionSub}>
                No scans uploaded yet. Use{" "}
                <Link href="/dashboard/patient/screening" className={styles.inlineLink}>
                  New screening
                </Link>{" "}
                to validate your first fundus or front-eye image.
              </p>
            )}
          </div>

          <div className={styles.panelCard}>
            <h2 className={styles.panelTitle}>A little care goes a long way</h2>
            <p className={styles.actionSub} style={{ lineHeight: 1.55 }}>
              Modality validation checks whether your uploaded photo is a fundus or
              front-eye image. Retara does not provide a medical diagnosis—always
              consult a qualified eye care specialist for clinical assessment.
            </p>
            <Link href="/dashboard/patient/doctors" className={styles.inlineLink}>
              Find an eye specialist →
            </Link>
          </div>
        </section>

        <MedicalDisclaimer variant="banner" showSpecialistLink />
      </div>
    </PatientShell>
  );
}
