"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import { verifyEmail, type AuthError } from "@/lib/api/auth";
import styles from "./VerifyEmailStatus.module.css";

type VerifyState = "loading" | "success" | "error";

export function VerifyEmailStatus() {
  const searchParams = useSearchParams();
  const prefersReducedMotion = useReducedMotion();
  const token = searchParams.get("token") ?? "";

  const [state, setState] = useState<VerifyState>("loading");
  const [error, setError] = useState<AuthError | null>(null);
  const startedRef = useRef(false);

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;

    let active = true;

    async function run() {
      const result = await verifyEmail(token);
      if (!active) return;
      if (result.ok) {
        setState("success");
        return;
      }
      setError(result.error);
      setState("error");
    }

    void run();

    return () => {
      active = false;
    };
  }, [token]);

  return (
    <LazyMotion features={domAnimation} strict>
      <m.div
        initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
        animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
        transition={{ duration: 0.24, ease: "easeOut" }}
        className={styles.card}
      >
        <p className={styles.eyebrow}>Patient account</p>
        <h1 className={styles.heading}>Email verification</h1>

        {state === "loading" && (
          <div className={styles.status} role="status" aria-live="polite">
            <span className={styles.spinner} aria-hidden="true" />
            <p className={styles.copy}>Verifying your email address…</p>
          </div>
        )}

        {state === "success" && (
          <div
            className={`${styles.panel} ${styles.panelSuccess}`}
            role="status"
            aria-live="polite"
          >
            <p className={styles.panelTitle}>Your email is verified</p>
            <p className={styles.copy}>
              Your patient account is active. Sign in to start your eye-health
              journey.
            </p>
            <Link href="/login?verified=1" className={styles.primaryLink}>
              Continue to sign in
            </Link>
          </div>
        )}

        {state === "error" && error && (
          <div
            className={`${styles.panel} ${styles.panelError}`}
            role="alert"
            aria-live="assertive"
          >
            <p className={styles.panelTitle}>We couldn’t verify this link</p>
            <p className={styles.copy}>{error.message}</p>
            <div className={styles.actions}>
              <Link href="/signup" className={styles.primaryLink}>
                Create an account
              </Link>
              <Link href="/login" className={styles.secondaryLink}>
                Back to sign in
              </Link>
            </div>
          </div>
        )}

        <p className={styles.disclaimer}>
          Preliminary screening only. Retara never provides a medical diagnosis,
          prescription, or dose.
        </p>
      </m.div>
    </LazyMotion>
  );
}
