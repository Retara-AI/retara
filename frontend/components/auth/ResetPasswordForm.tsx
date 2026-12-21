"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import {
  confirmPasswordReset,
  getPasswordPolicy,
  type AuthError,
} from "@/lib/api/auth";
import { AuthField } from "./AuthField";
import styles from "./AuthForm.module.css";

type Status = "idle" | "submitting" | "success";

const DEFAULT_MIN_PASSWORD_LENGTH = 12;

export function ResetPasswordForm() {
  const prefersReducedMotion = useReducedMotion();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const [minLength, setMinLength] = useState(DEFAULT_MIN_PASSWORD_LENGTH);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<AuthError | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  const passwordRef = useRef<HTMLInputElement>(null);
  const confirmRef = useRef<HTMLInputElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    void getPasswordPolicy().then((policy) => {
      if (active && policy?.min_length) {
        setMinLength(policy.min_length);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (error && alertRef.current) {
      alertRef.current.focus();
    }
  }, [error]);

  const hasMinLength = password.length >= minLength;
  const hasNumber = /\d/.test(password);
  const hasSymbol = /[^A-Za-z0-9\s]/.test(password);

  const isBusy = status === "submitting";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isBusy) return;

    if (!password) {
      setPasswordError("New password is required.");
      passwordRef.current?.focus();
      return;
    }
    if (!hasMinLength || !hasNumber || !hasSymbol) {
      setPasswordError(
        `Use at least ${minLength} characters, including a number and a symbol.`
      );
      passwordRef.current?.focus();
      return;
    }
    if (!confirm) {
      setConfirmError("Please confirm your new password.");
      confirmRef.current?.focus();
      return;
    }
    if (password !== confirm) {
      setConfirmError("Both passwords must match.");
      confirmRef.current?.focus();
      return;
    }

    setPasswordError(null);
    setConfirmError(null);
    setError(null);
    setStatus("submitting");

    const result = await confirmPasswordReset(token, password);
    if (result.ok) {
      setStatus("success");
      return;
    }

    setStatus("idle");
    setError(result.error);
  }

  const entry = prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 };
  const tokenMissing = !token;
  const showRequestNewLink =
    tokenMissing ||
    error?.code === "invalid_token" ||
    error?.code === "token_used" ||
    error?.code === "expired_token";
  const errorTitle =
    error?.code === "too_many_requests"
      ? "Too many attempts"
      : error?.code === "network_error"
        ? "Connection issue"
        : "We couldn't reset your password";

  return (
    <LazyMotion features={domAnimation} strict>
      <m.div
        className={styles.card}
        initial={entry}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.24, ease: "easeOut" }}
      >
        <p className={styles.eyebrow}>Welcome to Retara</p>
        <h1 className={styles.heading}>Choose a new password</h1>
        <p className={styles.subtitle}>
          Pick a strong password you&apos;ll use the next time you sign in. Reset
          links expire in 1 hour and can only be used once.
        </p>

        {tokenMissing && (
          <div role="alert" className={`${styles.banner} ${styles.bannerError}`}>
            <div className={styles.bannerContent}>
              <p className={styles.bannerTitle}>This reset link isn&apos;t valid</p>
              <p>
                The reset link is missing or incomplete. Request a new link and
                open the latest email.
              </p>
              <div className={styles.bannerActions}>
                <Link href="/forgot-password" className={styles.inlineActionLink}>
                  Request a new link
                </Link>
              </div>
            </div>
          </div>
        )}

        {error && (
          <div
            ref={alertRef}
            tabIndex={-1}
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
              <p className={styles.bannerTitle}>{errorTitle}</p>
              <p>{error.message}</p>
              {showRequestNewLink && (
                <div className={styles.bannerActions}>
                  <Link href="/forgot-password" className={styles.inlineActionLink}>
                    Request a new link
                  </Link>
                </div>
              )}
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
              <p className={styles.bannerTitle}>Password changed</p>
              <p>Your new password is active. You can sign in now.</p>
              <div className={styles.bannerActions}>
                <Link href="/login" className={styles.inlineActionLink}>
                  Continue to sign in
                </Link>
              </div>
            </div>
          </div>
        ) : (
          !tokenMissing && (
            <form onSubmit={handleSubmit} className={styles.form} noValidate>
              <AuthField
                id="reset-password"
                name="password"
                label="New password"
                type="password"
                value={password}
                onChange={(value) => {
                  setPassword(value);
                  if (passwordError) setPasswordError(null);
                }}
                placeholder="Create a strong password"
                autoComplete="new-password"
                disabled={isBusy}
                error={passwordError ?? undefined}
                hint={`At least ${minLength} characters, including a number and a symbol.`}
                inputRef={passwordRef}
                enablePasswordToggle
                allowClipboard
              />

              {password.length > 0 && (
                <ul className={styles.ruleList} aria-label="Password requirements">
                  <li
                    className={`${styles.ruleItem} ${
                      hasMinLength ? styles.ruleItemMet : ""
                    }`}
                  >
                    <span aria-hidden="true">{hasMinLength ? "✓" : "•"}</span>
                    <span>{minLength}+ characters</span>
                  </li>
                  <li
                    className={`${styles.ruleItem} ${
                      hasNumber ? styles.ruleItemMet : ""
                    }`}
                  >
                    <span aria-hidden="true">{hasNumber ? "✓" : "•"}</span>
                    <span>Number</span>
                  </li>
                  <li
                    className={`${styles.ruleItem} ${
                      hasSymbol ? styles.ruleItemMet : ""
                    }`}
                  >
                    <span aria-hidden="true">{hasSymbol ? "✓" : "•"}</span>
                    <span>Symbol</span>
                  </li>
                </ul>
              )}

              <AuthField
                id="reset-confirm"
                name="confirm"
                label="Confirm new password"
                type="password"
                value={confirm}
                onChange={(value) => {
                  setConfirm(value);
                  if (confirmError) setConfirmError(null);
                }}
                placeholder="Repeat the new password"
                autoComplete="new-password"
                disabled={isBusy}
                error={confirmError ?? undefined}
                inputRef={confirmRef}
                enablePasswordToggle
                allowClipboard
              />

              <button
                type="submit"
                disabled={isBusy}
                aria-busy={isBusy}
                className={styles.submitBtn}
              >
                {isBusy ? "Updating password..." : "Set new password"}
              </button>
            </form>
          )
        )}

        <div className={styles.divider} />
        <p className={styles.switchPrompt}>
          <Link href="/login" className={styles.switchLink}>
            Back to sign in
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
