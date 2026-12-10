"use client";

import { useEffect, useState } from "react";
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

  // No "already started" ref here: React Strict Mode runs setup -> cleanup ->
  // setup on the same instance, so a ref guard set in run #1 makes run #2 bail
  // out while run #1's `active` flag is already false — no setState ever fires
  // and the page would sit on the spinner forever. The `active` flag alone is
  // the correct guard: it cancels the stale run and lets run #2 complete.
  useEffect(() => {
    let active = true;

    async function run() {
      const result = await verifyEmail(token);
      if (!active) return;

      // A verify token is only marked used inside the same transaction that
      // sets is_email_verified, so "already used" means the address IS
      // verified — it happens on a refresh or a second click of the link.
      if (result.ok || result.error.code === "token_used") {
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
