import type { Metadata } from "next";
import Link from "next/link";
import { SuperAdminShell } from "@/components/super-admin/SuperAdminShell";
import styles from "@/components/super-admin/SuperAdminShell.module.css";

export const metadata: Metadata = {
  title: "Audit Logs · Super Admin · Retara",
  description: "Super Admin audit log overview.",
};

export default function SuperAdminAuditPage() {
  return (
    <SuperAdminShell breadcrumb="Audit logs">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>RETARA PLATFORM · SUPER ADMIN</p>
          <h1 className={styles.pageTitle}>Audit logs</h1>
          <p className={styles.pageSubtitle}>
            Account creation events are recorded atomically in PostgreSQL (`audit_log`).
          </p>
        </div>
        <Link href="/super-admin/clinics" className={styles.primaryBtn}>
          Onboard organization
        </Link>
      </div>

      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Audit log viewer (ADM-06)</h2>
        <p className={styles.pageSubtitle}>
          The read-only Audit Log API and table viewer are scheduled for a separate ticket. Every clinic and pharmacy account created from Eye clinics or Pharmacies already writes an immutable `account_created` entry.
        </p>
      </section>
    </SuperAdminShell>
  );
}
