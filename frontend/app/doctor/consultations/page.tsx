import type { Metadata } from "next";
import Link from "next/link";
import { DoctorShell } from "@/components/doctor/DoctorShell";
import styles from "@/components/doctor/DoctorShell.module.css";

export const metadata: Metadata = {
  title: "Consultations · Doctor · Retara",
};

export default function DoctorConsultationsPage() {
  return (
    <DoctorShell breadcrumb="Consultations">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>DOCTOR WORKSPACE</p>
          <h1 className={styles.pageTitle}>Consultations</h1>
          <p className={styles.pageSubtitle}>Scheduled for Sprint 2.</p>
        </div>
        <Link href="/doctor/profile" className={styles.primaryBtn}>
          Profile &amp; schedule
        </Link>
      </div>
      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Coming in Sprint 2</h2>
        <p className={styles.cardSubtitle}>
          Consultation queues and notes will be added in Sprint 2.
        </p>
      </section>
    </DoctorShell>
  );
}
