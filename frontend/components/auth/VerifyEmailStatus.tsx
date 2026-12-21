"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import {
  resendVerificationEmail,
  verifyEmail,
  type AuthError,
} from "@/lib/api/auth";
import styles from "./VerifyEmailStatus.module.css";

type VerifyState = "loading" | "success" | "error";

function formatRetryAfter(seconds: number): string {
  if (seconds < 60) {
    return `${seconds} second${seconds === 1 ? "" : "s"}`;
  }
  const minutes = Math.ceil(seconds / 60);
  return `${minutes} minute${minutes === 1 ? "" : "s"}`;
}

export function VerifyEmailStatus() {
  const searchParams = useSearchParams();
  const prefersReducedMotion = useReducedMotion();
  const token = searchParams.get("token") ?? "";

  const [state, setState] = useState<VerifyState>("loading");
  const [error, setError] = useState<AuthError | null>(null);

  const [resendEmail, setResendEmail] = useState("");
  const [resending, setResending] = useState(false);
  const [resendSuccess, setResendSuccess] = useState<string | null>(null);
  const [resendError, setResendError] = useState<AuthError | null>(null);
  const [cooldownSeconds, setCooldownSeconds] = useState(0);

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

  useEffect(() => {
    if (cooldownSeconds <= 0) {
      return;
    }
    const timer = window.setInterval(() => {
      setCooldownSeconds((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => {
      window.clearInterval(timer);
    };
  }, [cooldownSeconds]);

  async function handleResend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (resending || cooldownSeconds > 0) {
      return;
    }

    const trimmed = resendEmail.trim();
    if (!trimmed) {
      setResendSuccess(null);
      setResendError({
        code: "validation_error",
        message: "Please enter your email address.",
      });
      return;
    }

    setResending(true);
    setResendSuccess(null);
    setResendError(null);

    const result = await resendVerificationEmail(trimmed);
    setResending(false);

    if (result.ok) {
      setResendSuccess(result.message);
      return;
    }

    setResendError(result.error);
    if (
      result.error.code === "too_many_requests" &&
      result.error.retryAfterSeconds &&
      result.error.retryAfterSeconds > 0
    ) {
      setCooldownSeconds(result.error.retryAfterSeconds);
    }
  }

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
          <>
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

            <section
              className={styles.resendSection}
              aria-labelledby="resend-verification-heading"
            >
              <h2
                id="resend-verification-heading"
                className={styles.resendHeading}
              >
                Need a new verification link?
              </h2>
              <p className={styles.resendCopy}>
                Enter the email address you registered with to request a new
                link.
              </p>

              <form onSubmit={handleResend} className={styles.resendForm} noValidate>
                <label htmlFor="resend-email" className={styles.label}>
                  Email address
                </label>
                <input
                  id="resend-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  value={resendEmail}
                  onChange={(event) => setResendEmail(event.target.value)}
                  className={styles.input}
                  disabled={resending}
                  required
                />
                <button
                  type="submit"
                  className={styles.resendButton}
                  disabled={resending || cooldownSeconds > 0}
                >
                  {resending
                    ? "Sending..."
                    : cooldownSeconds > 0
                      ? `Try again in ${formatRetryAfter(cooldownSeconds)}`
                      : "Resend verification email"}
                </button>
              </form>

              {resendSuccess && (
                <div
                  className={`${styles.panel} ${styles.panelSuccess} ${styles.resendFeedback}`}
                  role="status"
                  aria-live="polite"
                >
                  <p className={styles.copy}>{resendSuccess}</p>
                </div>
              )}

              {resendError && (
                <div
                  className={`${styles.panel} ${
                    resendError.code === "too_many_requests"
                      ? styles.panelWarning
                      : styles.panelError
                  } ${styles.resendFeedback}`}
                  role="alert"
                  aria-live="assertive"
                >
                  <p className={styles.copy}>
                    {resendError.code === "too_many_requests" &&
                    cooldownSeconds > 0
                      ? `${resendError.message} You can request another link in ${formatRetryAfter(cooldownSeconds)}.`
                      : resendError.message}
                  </p>
                </div>
              )}
            </section>
          </>
        )}

        <p className={styles.disclaimer}>
          Preliminary screening only. Retara never provides a medical diagnosis,
          prescription, or dose.
        </p>
      </m.div>
    </LazyMotion>
  );
}
