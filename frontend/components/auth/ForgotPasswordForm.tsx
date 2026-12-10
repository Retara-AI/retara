"use client";

import { useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import { requestPasswordReset, type AuthError } from "@/lib/api/auth";
import { AuthField } from "./AuthField";
import styles from "./AuthForm.module.css";

type Status = "idle" | "submitting" | "success";

export function ForgotPasswordForm() {
  const prefersReducedMotion = useReducedMotion();

  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<AuthError | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState("");

  const emailRef = useRef<HTMLInputElement>(null);

  const isBusy = status === "submitting";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isBusy) return;

    const trimmed = email.trim();
    if (!trimmed) {
      setFieldError("Email address is required.");
      emailRef.current?.focus();
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setFieldError("Enter a valid email address.");
      emailRef.current?.focus();
      return;
    }

    setFieldError(null);
    setError(null);
    setStatus("submitting");

    const result = await requestPasswordReset(trimmed);
    if (result.ok) {
      setSentTo(trimmed);
      setStatus("success");
      return;
    }

    setStatus("idle");
    setError(result.error);
  }

  return (
    <LazyMotion features={domAnimation} strict>
      <m.div
        className={styles.card}
        initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.24, ease: "easeOut" }}
      >
        <p className={styles.eyebrow}>Welcome to Retara</p>
        <h1 className={styles.heading}>Forgot your password?</h1>
        <p className={styles.subtitle}>
          Enter the email you signed up with and we’ll send you a link to choose
          a new one.
        </p>

        {error && (
          <div
            role="alert"
            aria-live="assertive"
            className={`${styles.banner} ${styles.bannerError}`}
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              className={styles.bannerIcon}
              aria-hidden="true"
            >
              <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeWidth="1.75" />
              <path
                d="M12 7.75V12.75"
                stroke="currentColor"
                strokeWidth="1.75"
                strokeLinecap="round"
              />
              <circle cx="12" cy="16.25" r="1" fill="currentColor" />
            </svg>
            <div className={styles.bannerContent}>
              <p className={styles.bannerTitle}>We couldn’t send the link</p>
              <p>{error.message}</p>
            </div>
          </div>
        )}

        {status === "success" ? (
          <div
            role="status"
            aria-live="polite"
            className={`${styles.banner} ${styles.bannerSuccess}`}
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              className={styles.bannerIcon}
              aria-hidden="true"
            >
              <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeWidth="1.75" />
              <path
                d="M8 12.5L11 15.5L16 9.5"
                stroke="currentColor"
                strokeWidth="1.75"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <div className={styles.bannerContent}>
              <p className={styles.bannerTitle}>Check your email</p>
              <p>
                If <strong>{sentTo}</strong> is registered, a reset link is on
                its way. It expires in 1 hour and can only be used once.
              </p>
              <div className={styles.bannerActions}>
                <Link href="/login" className={styles.inlineActionLink}>
                  Back to sign in
                </Link>
              </div>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className={styles.form} noValidate>
            <AuthField
              id="forgot-email"
              name="email"
              label="Email address"
              type="email"
              value={email}
              onChange={(value) => {
                setEmail(value);
                if (fieldError) setFieldError(null);
              }}
              placeholder="you@example.com"
              autoComplete="email"
              disabled={isBusy}
              error={fieldError ?? undefined}
              inputRef={emailRef}
            />

            <button
              type="submit"
              disabled={isBusy}
              aria-busy={isBusy}
              className={styles.submitBtn}
            >
              {isBusy ? "Sending link…" : "Send reset link"}
            </button>
          </form>
        )}

        <div className={styles.divider} />
        <p className={styles.switchPrompt}>
          Remembered it?{" "}
          <Link href="/login" className={styles.switchLink}>
            Sign in
          </Link>
        </p>

        <p className={styles.disclaimer}>
          Preliminary screening only. Retara never provides a medical diagnosis,
          prescription, or dose.
        </p>
      </m.div>
    </LazyMotion>
  );
}
