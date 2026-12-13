import type { Metadata } from "next";
import Link from "next/link";
import { DoctorShell } from "@/components/doctor/DoctorShell";
import styles from "@/components/doctor/DoctorShell.module.css";

export const metadata: Metadata = {
  title: "Settings · Doctor · Retara",
};

export default function DoctorSettingsPage() {
  return (
    <DoctorShell breadcrumb="Settings">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>DOCTOR WORKSPACE</p>
          <h1 className={styles.pageTitle}>Settings</h1>
          <p className={styles.pageSubtitle}>Account and workspace preferences.</p>
        </div>
        <Link href="/doctor/profile" className={styles.primaryBtn}>
          Profile &amp; schedule
        </Link>
      </div>
      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Doctor profile &amp; schedule</h2>
        <p className={styles.cardSubtitle}>
          Update your specialty, city, consultation fee, and availability slots from Profile &amp; schedule.
        </p>
      </section>
    </DoctorShell>
  );
}
