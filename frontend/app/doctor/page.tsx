"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { getMyDoctorProfile, type DoctorProfile } from "@/lib/api/doctors";
import { DoctorShell } from "@/components/doctor/DoctorShell";
import styles from "@/components/doctor/DoctorShell.module.css";

export default function DoctorDashboardPage() {
  const [profile, setProfile] = useState<DoctorProfile | null>(null);

  useEffect(() => {
    let active = true;
    void getMyDoctorProfile().then((res) => {
      if (active && res.ok) {
        setProfile(res.doctor);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const displayName = profile?.full_name || "Doctor";

  return (
    <DoctorShell breadcrumb="Dashboard" clinicName={profile?.clinic_name}>
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>DOCTOR WORKSPACE</p>
          <h1 className={styles.pageTitle}>Welcome, {displayName}</h1>
          <p className={styles.pageSubtitle}>
            Your day, organized around better patient care.
          </p>
        </div>

        <Link href="/doctor/profile" className={styles.primaryBtn}>
          Profile &amp; schedule &rarr;
        </Link>
      </div>

      <div className={styles.infoBanner}>
        Live profile and availability slots are connected to{" "}
        <strong>/api/doctors/me/profile/</strong>. Consultations and patient queues
        below are Sprint 2 placeholders until appointment booking lands.
      </div>

      <section className={styles.kpiGrid} aria-label="Doctor profile summary">
        <article className={styles.card}>
          <p className={styles.kpiLabel}>Specialty</p>
          <p className={styles.kpiValue} style={{ fontSize: 20 }}>
            {profile?.specialty || "Not set"}
          </p>
          <p className={styles.kpiSub}>{profile?.city || "City not set"}</p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Consultation fee</p>
          <p className={styles.kpiValue} style={{ fontSize: 20 }}>
            {profile?.consultation_fee ?? "Not set"}
          </p>
          <p className={styles.kpiSub}>
            {profile?.is_active ? "Visible in active search" : "Hidden from search"}
          </p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Availability slots</p>
          <p className={styles.kpiValue}>{profile?.availability.length ?? 0}</p>
          <p className={styles.kpiSub}>Saved in availability_slot</p>
        </article>
      </section>

      <div className={styles.dashboardSplit}>
        <section className={styles.card}>
          <h2 className={styles.cardTitle}>Today&apos;s patient queue (Sprint 2)</h2>
          <p className={styles.cardSubtitle}>
            Appointment booking and consultation queues will appear here once Sprint 2 scheduling endpoints are implemented.
          </p>
        </section>

        <section className={styles.card}>
          <h2 className={styles.cardTitle}>Profile completeness</h2>
          <p className={styles.cardSubtitle}>
            Keep your specialty, city, fee, and availability slots up to date so patients can discover your profile.
          </p>
          <div style={{ marginTop: 16 }}>
            <Link href="/doctor/profile" className={styles.secondaryBtn}>
              Edit profile &amp; availability
            </Link>
          </div>
        </section>
      </div>
    </DoctorShell>
  );
}
