"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import {
  formatRoleLabel,
  getMe,
  logout,
  type AuthUser,
} from "@/lib/api/auth";
import { RetaraLogo } from "@/components/auth/RetaraLogo";
import styles from "./DashboardStub.module.css";

export function DashboardStub() {
  const router = useRouter();
  const prefersReducedMotion = useReducedMotion();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  const fetchSession = useCallback(async () => {
    const result = await getMe({ redirectOn401: true });
    if (result.ok) {
      if (result.user.must_change_password) {
        router.replace("/change-password");
        return;
      }
      setUser(result.user);
      setLoading(false);
      return;
    }

    if (result.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    setLoadError(result.error.message);
    setLoading(false);
  }, [router]);

  useEffect(() => {
    let active = true;

    async function runInitialCheck() {
      const result = await getMe({ redirectOn401: true });
      if (!active) return;

      if (result.ok) {
        if (result.user.must_change_password) {
          router.replace("/change-password");
          return;
        }
        setUser(result.user);
        setLoading(false);
        return;
      }

      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }

      setLoadError(result.error.message);
      setLoading(false);
    }

    void runInitialCheck();

    return () => {
      active = false;
    };
  }, [router]);

  function handleRetry() {
    setLoading(true);
    setLoadError(null);
    void fetchSession();
  }

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError(null);

    const result = await logout();
    if (result.ok) {
      router.replace("/login");
      return;
    }

    setLoggingOut(false);
    setLogoutError(result.error.message);
  }

  return (
    <LazyMotion features={domAnimation} strict>
      <div className={styles.shell}>
        <header className={styles.header}>
          <div className={styles.headerInner}>
            <div className={styles.brandGroup}>
              <RetaraLogo variant="workspace" href="/dashboard" />
              <span className={styles.breadcrumbDivider} aria-hidden="true" />
              <span className={styles.breadcrumb}>Dashboard</span>
            </div>

            <div className={styles.userActions}>
              {loading ? (
                <div
                  className={`${styles.skeletonBar} ${styles.skeletonIdentity}`}
                  aria-hidden="true"
                />
              ) : user ? (
                <>
                  <div className={styles.identityPill}>
                    <span className={styles.statusDot} aria-hidden="true" />
                    <span>
                      Signed in as <strong>{user.username}</strong> (
                      {formatRoleLabel(user.role)})
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => void handleLogout()}
                    disabled={loggingOut}
                    aria-busy={loggingOut}
                    className={styles.logoutBtn}
                  >
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      aria-hidden="true"
                    >
                      <path
                        d="M9 21H5A2 2 0 013 19V5A2 2 0 015 3H9M16 17L21 12L16 7M21 12H9"
                        stroke="currentColor"
                        strokeWidth="1.75"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                    <span>{loggingOut ? "Signing out..." : "Log out"}</span>
                  </button>
                </>
              ) : null}
            </div>
          </div>
        </header>

        <main className={styles.main}>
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
            ) : loadError ? (
              <div>
                <p className={styles.eyebrow}>Session check</p>
                <h1 className={styles.title}>Unable to load your workspace</h1>
                <div role="alert" className={styles.errorBox}>
                  <span>{loadError}</span>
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

                <p className={styles.disclaimer}>
                  Preliminary screening only. Retara never provides a medical
                  diagnosis, prescription, or dose. Always consult a qualified
                  eye-care specialist.
                </p>
              </div>
            ) : null}
          </m.section>
        </main>
      </div>
    </LazyMotion>
  );
}
