"use client";

import Link from "next/link";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import { formatRoleLabel } from "@/lib/api/auth";
import { useSession } from "@/lib/useSession";
import { WorkspaceShell } from "@/components/workspace/WorkspaceShell";
import styles from "./DashboardStub.module.css";

export function DashboardStub() {
  const prefersReducedMotion = useReducedMotion();
  const {
    user,
    loading,
    error,
    loggingOut,
    logoutError,
    reload,
    logout,
  } = useSession();

  function handleRetry() {
    reload();
  }

  return (
    <LazyMotion features={domAnimation} strict>
      <WorkspaceShell
        breadcrumb="Dashboard"
        user={user}
        loading={loading}
        onLogout={() => void logout()}
        loggingOut={loggingOut}
      >
        <m.section
          initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
          animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
          transition={{ duration: 0.24, ease: "easeOut" }}
          className={styles.stubCard}
          aria-live="polite"
        >
          {loading ? (
            <div aria-busy="true" aria-label="Loading workspace">
              <div className={`${styles.skeletonBar} ${styles.skeletonTitle}`} />
              <div className={`${styles.skeletonBar} ${styles.skeletonCopy}`} />
            </div>
          ) : error ? (
            <div>
              <p className={styles.eyebrow}>Session check</p>
              <h1 className={styles.title}>Unable to load your workspace</h1>
              <div role="alert" className={styles.errorBox}>
                <span>{error}</span>
                <button
                  type="button"
                  onClick={handleRetry}
                  className={styles.retryBtn}
                >
                  Try again
                </button>
              </div>
            </div>
          ) : user ? (
            <div>
              <p className={styles.eyebrow}>
                {formatRoleLabel(user.role)} workspace
              </p>
              <h1 className={styles.title}>
                Signed in as {user.username} ({formatRoleLabel(user.role)})
              </h1>
              <p className={styles.copy}>
                Your session is active. Role-specific workspaces for eye
                screening, appointments, and clinical review will appear here.
              </p>

              {logoutError && (
                <div role="alert" className={styles.errorBox}>
                  <span>{logoutError}</span>
                </div>
              )}

              <div className={styles.quickLinks}>
                <Link href="/dashboard/search" className={styles.quickLink}>
                  Find eye care
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    aria-hidden="true"
                  >
                    <path
                      d="M5 12H19M13 6L19 12L13 18"
                      stroke="currentColor"
                      strokeWidth="1.75"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </Link>
                {user.role === "clinic_admin" && (
                  <Link href="/dashboard/doctors" className={styles.quickLink}>
                    Manage doctors
                    <svg
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      aria-hidden="true"
                    >
                      <path
                        d="M5 12H19M13 6L19 12L13 18"
                        stroke="currentColor"
                        strokeWidth="1.75"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  </Link>
                )}
              </div>

              <p className={styles.disclaimer}>
                Preliminary screening only. Retara never provides a medical
                diagnosis, prescription, or dose. Always consult a qualified
                eye-care specialist.
              </p>
            </div>
          ) : null}
        </m.section>
      </WorkspaceShell>
    </LazyMotion>
  );
}
