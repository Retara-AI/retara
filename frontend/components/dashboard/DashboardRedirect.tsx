"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getMe, roleToPath } from "@/lib/api/auth";
import styles from "./WorkspaceShell.module.css";

export function DashboardRedirect() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  useEffect(() => {
    let active = true;

    async function run() {
      const result = await getMe({ redirectOn401: true });
      if (!active) return;

      if (result.ok) {
        router.replace(
          result.user.must_change_password
            ? "/change-password"
            : roleToPath(result.user.role)
        );
        return;
      }

      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }

      setError(result.error.message);
    }

    void run();

    return () => {
      active = false;
    };
  }, [router]);

  function handleRetry() {
    setRetrying(true);
    setError(null);
    void getMe({ redirectOn401: true }).then((result) => {
      if (result.ok) {
        router.replace(
          result.user.must_change_password
            ? "/change-password"
            : roleToPath(result.user.role)
        );
        return;
      }
      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }
      setError(result.error.message);
      setRetrying(false);
    });
  }

  return (
    <div className={styles.shell}>
      <main className={styles.main}>
        {error ? (
          <section className={styles.card}>
            <p className={styles.eyebrow}>Workspace</p>
            <h1 className={styles.title}>Unable to open your workspace</h1>
            <div role="alert" className={styles.errorBox}>
              <span>{error}</span>
              <button
                type="button"
                onClick={handleRetry}
                disabled={retrying}
                className={styles.retryBtn}
              >
                Try again
              </button>
            </div>
          </section>
        ) : (
          <div
            className={styles.loadingCard}
            aria-busy="true"
            aria-label="Opening your workspace"
          >
            <div className={`${styles.skeletonBar} ${styles.skeletonTitle}`} />
            <div className={`${styles.skeletonBar} ${styles.skeletonCopy}`} />
          </div>
        )}
      </main>
    </div>
  );
}
