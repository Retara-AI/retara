import type { Metadata } from "next";
import Link from "next/link";
import { DoctorShell } from "@/components/doctor/DoctorShell";
import styles from "@/components/doctor/DoctorShell.module.css";

export const metadata: Metadata = {
  title: "Patients · Doctor · Retara",
};

export default function DoctorPatientsPage() {
  return (
    <DoctorShell breadcrumb="Patients">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>DOCTOR WORKSPACE</p>
          <h1 className={styles.pageTitle}>Patients</h1>
          <p className={styles.pageSubtitle}>Scheduled for Sprint 2.</p>
        </div>
        <Link href="/doctor/profile" className={styles.primaryBtn}>
          Profile &amp; schedule
        </Link>
      </div>
      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Coming in Sprint 2</h2>
        <p className={styles.cardSubtitle}>
          Authorized patient cases and shared screening reports will appear here in Sprint 2.
        </p>
      </section>
    </DoctorShell>
  );
}
