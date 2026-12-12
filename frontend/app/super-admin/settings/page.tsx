import type { Metadata } from "next";
import Link from "next/link";
import { SuperAdminShell } from "@/components/super-admin/SuperAdminShell";
import styles from "@/components/super-admin/SuperAdminShell.module.css";

export const metadata: Metadata = {
  title: "System Settings · Super Admin · Retara",
  description: "Super Admin platform settings.",
};

export default function SuperAdminSettingsPage() {
  return (
    <SuperAdminShell breadcrumb="System settings">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>RETARA PLATFORM · SUPER ADMIN</p>
          <h1 className={styles.pageTitle}>System settings</h1>
          <p className={styles.pageSubtitle}>
            Platform security and organization onboarding defaults.
          </p>
        </div>
        <Link href="/super-admin" className={styles.secondaryBtn}>
          Back to dashboard
        </Link>
      </div>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Onboarding &amp; security policy</h2>
        <p className={styles.pageSubtitle}>
          Clinic Administrator and Pharmacy User accounts receive a temporary password by email and must change it at first login. System configuration controls will be expanded in upcoming tickets.
        </p>
      </section>
    </SuperAdminShell>
  );
}
