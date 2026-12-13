import type { Metadata } from "next";
import Link from "next/link";
import { SuperAdminShell } from "@/components/super-admin/SuperAdminShell";
import styles from "@/components/super-admin/SuperAdminShell.module.css";

export const metadata: Metadata = {
  title: "Super Admin Dashboard · Retara",
  description: "Platform administration overview for eye clinics and pharmacies.",
};

export default function SuperAdminDashboardPage() {
  return (
    <SuperAdminShell breadcrumb="Dashboard">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>RETARA PLATFORM · SUPER ADMIN</p>
          <h1 className={styles.pageTitle}>A pulse on the entire platform</h1>
          <p className={styles.pageSubtitle}>
            AI performance, connected care, and operational health in one view.
          </p>
        </div>
        <span className={styles.previewPill}>
          <span className={styles.previewDot} aria-hidden="true" />
          Monitoring UI preview
        </span>
      </div>

      <div className={styles.infoBanner}>
        Preview metrics below are UI placeholders until platform analytics endpoints land. Use{" "}
        <strong>Eye clinics</strong> or <strong>Pharmacies</strong> below to onboard live organization accounts.
      </div>

      <section className={styles.kpiGrid} aria-label="Platform performance preview">
        <article className={styles.card}>
          <p className={styles.kpiLabel}>DR grading · QWK (preview)</p>
          <p className={styles.kpiValue}>0.912</p>
          <p className={styles.kpiDelta}>Target &ge; 0.85 · Above target</p>
        </article>
        <article className={styles.card}>
          <p className={styles.kpiLabel}>Glaucoma · AUROC (preview)</p>
          <p className={styles.kpiValue}>0.964</p>
          <p className={styles.kpiDelta}>Target &ge; 0.90 · Above target</p>
        </article>
        <article className={styles.card}>
          <p className={styles.kpiLabel}>Image rejection rate (preview)</p>
          <p className={styles.kpiValue}>4.2%</p>
          <p className={styles.kpiDelta}>Quality threshold · Below 5%</p>
        </article>
        <article className={styles.card}>
          <p className={styles.kpiLabel}>Screenings today (preview)</p>
          <p className={styles.kpiValue}>1,284</p>
          <p className={styles.kpiDelta}>99.6% processed successfully</p>
        </article>
      </section>

      <div className={styles.overviewSplit}>
        <section className={styles.card} aria-label="Model performance preview">
          <div className={styles.cardHeader}>
            <h2 className={styles.cardTitle}>Model performance · Last 7 days (preview)</h2>
            <div className={styles.legend}>
              <span className={styles.legendItem}>
                <span className={styles.legendDotBlue} aria-hidden="true" />
                DR QWK
              </span>
              <span className={styles.legendItem}>
                <span className={styles.legendDotGreen} aria-hidden="true" />
                AUROC
              </span>
            </div>
          </div>
          <svg
            viewBox="0 0 560 175"
            width="100%"
            height="175"
            role="img"
            aria-label="7-day model performance preview chart"
          >
            <line x1="40" y1="25" x2="540" y2="25" stroke="#E2E8F0" strokeWidth="1" />
            <line x1="40" y1="75" x2="540" y2="75" stroke="#E2E8F0" strokeWidth="1" />
            <line x1="40" y1="125" x2="540" y2="125" stroke="#E2E8F0" strokeWidth="1" />
            <text x="8" y="29" fontSize="11" fill="#7A869A">1.00</text>
            <text x="8" y="79" fontSize="11" fill="#7A869A">0.95</text>
            <text x="8" y="129" fontSize="11" fill="#7A869A">0.85</text>
            <polyline
              fill="none"
              stroke="#0E7C5B"
              strokeWidth="2.4"
              points="55,66 132,63 209,58 286,62 363,54 440,57 525,51"
            />
            <polyline
              fill="none"
              stroke="#1040D0"
              strokeWidth="2.4"
              points="55,104 132,96 209,99 286,91 363,87 440,92 525,86"
            />
            <text x="45" y="156" fontSize="11" fill="#7A869A">09 Nov</text>
            <text x="122" y="156" fontSize="11" fill="#7A869A">10 Nov</text>
            <text x="199" y="156" fontSize="11" fill="#7A869A">11 Nov</text>
            <text x="276" y="156" fontSize="11" fill="#7A869A">12 Nov</text>
            <text x="353" y="156" fontSize="11" fill="#7A869A">13 Nov</text>
            <text x="430" y="156" fontSize="11" fill="#7A869A">14 Nov</text>
            <text x="505" y="156" fontSize="11" fill="#7A869A">15 Nov</text>
          </svg>
        </section>

        <section className={styles.card} aria-label="System health preview">
          <div className={styles.cardHeader}>
            <h2 className={styles.cardTitle}>System health (preview)</h2>
          </div>
          <div className={styles.healthList}>
            <div className={styles.healthRow}>
              <span>Inference API</span>
              <span className={styles.operationalPill}>Operational</span>
            </div>
            <div className={styles.healthRow}>
              <span>Report generation</span>
              <span className={styles.operationalPill}>Operational</span>
            </div>
            <div className={styles.healthRow}>
              <span>Image validation</span>
              <span className={styles.operationalPill}>Operational</span>
            </div>
            <div className={styles.healthRow}>
              <span>Care integrations</span>
              <span className={styles.operationalPill}>Operational</span>
            </div>
          </div>
          <p className={styles.healthFooter}>UI preview · Live health checks pending</p>
        </section>
      </div>

      <section className={styles.card} aria-label="Connected care network">
        <div className={styles.cardHeader}>
          <h2 className={styles.cardTitle}>Connected care network</h2>
        </div>
        <div className={styles.networkGrid}>
          <Link href="/super-admin/clinics" className={styles.networkActionCard}>
            <span className={styles.kpiLabel}>Eye clinics</span>
            <span className={styles.orgName}>Onboard &amp; invite</span>
            <span className={styles.orgCode}>Create Clinic Administrator accounts</span>
            <span className={styles.networkActionCta}>Manage eye clinics &rarr;</span>
          </Link>

          <Link href="/super-admin/pharmacies" className={styles.networkActionCard}>
            <span className={styles.kpiLabel}>Pharmacy branches</span>
            <span className={styles.orgName}>Onboard &amp; invite</span>
            <span className={styles.orgCode}>Create Pharmacy User accounts</span>
            <span className={styles.networkActionCta}>Manage pharmacies &rarr;</span>
          </Link>

          <Link href="/super-admin/audit" className={styles.networkActionCard}>
            <span className={styles.kpiLabel}>Audit logs</span>
            <span className={styles.orgName}>Accountability</span>
            <span className={styles.orgCode}>Account creation events logged</span>
            <span className={styles.networkActionCta}>View audit status &rarr;</span>
          </Link>

          <Link href="/super-admin/settings" className={styles.networkActionCard}>
            <span className={styles.kpiLabel}>System settings</span>
            <span className={styles.orgName}>Platform config</span>
            <span className={styles.orgCode}>Security &amp; onboarding defaults</span>
            <span className={styles.networkActionCta}>Open settings &rarr;</span>
          </Link>
        </div>
      </section>
    </SuperAdminShell>
  );
}
