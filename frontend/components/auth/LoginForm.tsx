"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AnimatePresence,
  LazyMotion,
  MotionConfig,
  domAnimation,
  m,
  useReducedMotion,
} from "motion/react";
import { getMe, login, roleToPath, type AuthError } from "@/lib/api/auth";
import { AuthField } from "./AuthField";
import styles from "./AuthForm.module.css";

interface LoginFormProps {
  reason?: string;
  registered?: boolean;
  verified?: boolean;
}

type FormStatus = "idle" | "submitting" | "success";

interface FieldErrors {
  identifier?: string;
  password?: string;
}

function formatCountdown(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  if (mins > 0) {
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  }
  return `${secs}s`;
}

export function LoginForm({ reason, registered, verified }: LoginFormProps) {
  const router = useRouter();
  const prefersReducedMotion = useReducedMotion();

  const [checkingSession, setCheckingSession] = useState(true);
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);

  const [status, setStatus] = useState<FormStatus>("idle");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [authError, setAuthError] = useState<AuthError | null>(null);
  const [errorTriggerCount, setErrorTriggerCount] = useState(0);

  const [lockTotalSeconds, setLockTotalSeconds] = useState(0);
  const [lockSecondsLeft, setLockSecondsLeft] = useState(0);
  const [wasLockedRecently, setWasLockedRecently] = useState(false);

  const identifierRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);

  // Check if the user already has a valid session
  useEffect(() => {
    let active = true;

    async function verifyExistingSession() {
      const me = await getMe({ redirectOn401: false });
      if (!active) return;

      if (me.ok) {
        const destination = me.user.must_change_password
          ? "/change-password"
          : roleToPath(me.user.role);
        router.replace(destination);
        return;
      }

      setCheckingSession(false);
    }

    void verifyExistingSession();

    return () => {
      active = false;
    };
  }, [router]);

  // Live countdown timer when account is locked (423)
  useEffect(() => {
    if (lockSecondsLeft <= 0) {
      return;
    }

    const timer = window.setInterval(() => {
      setLockSecondsLeft((prev) => {
        if (prev <= 1) {
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => window.clearInterval(timer);
  }, [lockSecondsLeft]);

  // Focus alert banner whenever a server/auth error is set
  useEffect(() => {
    if (authError && alertRef.current) {
      alertRef.current.focus();
    }
  }, [authError, errorTriggerCount]);

  const isLocked = lockSecondsLeft > 0;
  const isBusy = status === "submitting" || status === "success";

  async function submitCredentials() {
    if (isBusy || isLocked) {
      return;
    }

    const trimmedIdentifier = identifier.trim();
    const trimmedPassword = password.trim();
    const nextFieldErrors: FieldErrors = {};

    if (!trimmedIdentifier) {
      nextFieldErrors.identifier = "Username or email is required.";
    }
    if (!trimmedPassword) {
      nextFieldErrors.password = "Password is required.";
    }

    if (nextFieldErrors.identifier || nextFieldErrors.password) {
      setFieldErrors(nextFieldErrors);
      if (nextFieldErrors.identifier) {
        identifierRef.current?.focus();
      } else {
        passwordRef.current?.focus();
      }
      return;
    }

    setFieldErrors({});
    setAuthError(null);
    setWasLockedRecently(false);
    setStatus("submitting");

    const result = await login({
      identifier: trimmedIdentifier,
      password,
    });

    if (result.ok) {
      setStatus("success");
      const destination = result.user.must_change_password
        ? "/change-password"
        : roleToPath(result.user.role);

      const transitionDelay = prefersReducedMotion ? 120 : 380;
      window.setTimeout(() => {
        router.push(destination);
      }, transitionDelay);
      return;
    }

    setStatus("idle");
    setAuthError(result.error);
    setErrorTriggerCount((prev) => prev + 1);

    if (result.error.code === "account_locked") {
      const waitSeconds = Math.max(1, result.error.retryAfterSeconds ?? 15);
      setLockTotalSeconds(waitSeconds);
      setLockSecondsLeft(waitSeconds);
      setWasLockedRecently(true);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitCredentials();
  }

  function handleIdentifierChange(value: string) {
    setIdentifier(value);
    if (fieldErrors.identifier) {
      setFieldErrors((prev) => ({ ...prev, identifier: undefined }));
    }
  }

  function handlePasswordChange(value: string) {
    setPassword(value);
    if (fieldErrors.password) {
      setFieldErrors((prev) => ({ ...prev, password: undefined }));
    }
  }

  const staggerItem = (index: number) => ({
    initial: prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 },
    animate: prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0 },
    transition: {
      duration: 0.24,
      delay: prefersReducedMotion ? 0 : index * 0.04,
      ease: "easeOut" as const,
    },
  });

  if (checkingSession) {
    return (
      <LazyMotion features={domAnimation} strict>
        <div
          className={styles.skeletonWrap}
          aria-busy="true"
          aria-label="Checking session status"
        >
          <m.div
            className={`${styles.skeletonBar} ${styles.skeletonEyebrow}`}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut" }}
          />
          <m.div
            className={`${styles.skeletonBar} ${styles.skeletonTitle}`}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut", delay: 0.08 }}
          />
          <m.div
            className={`${styles.skeletonBar} ${styles.skeletonSubtitle}`}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut", delay: 0.14 }}
          />
          <m.div
            className={`${styles.skeletonBar} ${styles.skeletonField}`}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut", delay: 0.2 }}
          />
          <m.div
            className={`${styles.skeletonBar} ${styles.skeletonField}`}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut", delay: 0.26 }}
          />
          <m.div
            className={`${styles.skeletonBar} ${styles.skeletonButton}`}
            animate={{ opacity: [0.55, 0.9, 0.55] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut", delay: 0.32 }}
          />
        </div>
      </LazyMotion>
    );
  }

  const showExpiredBanner = reason === "expired" && !authError;
  const showRegisteredBanner = registered && !authError && !showExpiredBanner;
  const showVerifiedBanner =
    verified &&
    !authError &&
    !showExpiredBanner &&
    !showRegisteredBanner;

  const lockRatio =
    lockTotalSeconds > 0
      ? Math.max(0, Math.min(1, lockSecondsLeft / lockTotalSeconds))
      : 0;

  return (
    <MotionConfig reducedMotion="user">
      <LazyMotion features={domAnimation} strict>
        <m.div
          className={styles.card}
          animate={
            status === "success"
              ? prefersReducedMotion
                ? { opacity: 0 }
                : { opacity: 0, y: -6 }
              : { opacity: 1, y: 0 }
          }
          transition={{ duration: 0.24, ease: "easeOut" }}
        >
          <m.div {...staggerItem(0)}>
            <p className={styles.eyebrow}>Welcome to Retara</p>
            <h1 className={styles.heading}>Welcome back</h1>
            <p className={styles.subtitle}>
              Your eye health journey continues here.
            </p>
          </m.div>

          {showExpiredBanner && (
            <div
              role="status"
              aria-live="polite"
              className={`${styles.banner} ${styles.bannerInfo}`}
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
                  d="M12 7.5V12.5L15 14"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <div className={styles.bannerContent}>
                <p className={styles.bannerTitle}>Session expired</p>
                <p>Your session ended due to inactivity. Please sign in again.</p>
              </div>
            </div>
          )}

          {showVerifiedBanner && (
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
                  d="M8.5 12.2L10.8 14.5L15.8 9.5"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <div className={styles.bannerContent}>
                <p className={styles.bannerTitle}>Email verified</p>
                <p>Your account is active. Sign in to continue.</p>
              </div>
            </div>
          )}

          {showRegisteredBanner && (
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
                  d="M8.5 12.2L10.8 14.5L15.8 9.5"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <div className={styles.bannerContent}>
                <p className={styles.bannerTitle}>Account created</p>
                <p>Sign in with your new credentials to access your account.</p>
              </div>
            </div>
          )}

          <AnimatePresence mode="wait">
            {authError && (
              <m.div
                key={`${authError.code}-${errorTriggerCount}`}
                ref={alertRef}
                tabIndex={-1}
                role="alert"
                aria-live="assertive"
                initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: 0 }}
                animate={
                  prefersReducedMotion
                    ? { opacity: 1 }
                    : authError.code === "account_locked"
                      ? { opacity: 1, y: 0 }
                      : { opacity: 1, x: [0, -6, 6, -4, 4, 0] }
                }
                exit={{ opacity: 0 }}
                transition={{ duration: 0.32, ease: "easeOut" }}
                className={`${styles.banner} ${
                  authError.code === "account_locked"
                    ? styles.bannerLocked
                    : styles.bannerError
                }`}
              >
                <div className={styles.bannerRow}>
                  {authError.code === "account_locked" ? (
                    <svg
                      width="18"
                      height="18"
                      viewBox="0 0 24 24"
                      fill="none"
                      className={styles.bannerIcon}
                      aria-hidden="true"
                    >
                      <rect
                        x="4.5"
                        y="10.5"
                        width="15"
                        height="10"
                        rx="2"
                        stroke="currentColor"
                        strokeWidth="1.75"
                      />
                      <path
                        d="M8 10.5V7.5C8 5.29 9.79 3.5 12 3.5C14.21 3.5 16 5.29 16 7.5V10.5"
                        stroke="currentColor"
                        strokeWidth="1.75"
                        strokeLinecap="round"
                      />
                    </svg>
                  ) : (
                    <svg
                      width="18"
                      height="18"
                      viewBox="0 0 24 24"
                      fill="none"
                      className={styles.bannerIcon}
                      aria-hidden="true"
                    >
                      <circle
                        cx="12"
                        cy="12"
                        r="9.5"
                        stroke="currentColor"
                        strokeWidth="1.75"
                      />
                      <path
                        d="M12 7.75V12.75"
                        stroke="currentColor"
                        strokeWidth="1.75"
                        strokeLinecap="round"
                      />
                      <circle cx="12" cy="16.25" r="1" fill="currentColor" />
                    </svg>
                  )}

                  <div className={styles.bannerContent}>
                    <p className={styles.bannerTitle}>
                      {authError.code === "account_locked"
                        ? isLocked
                          ? "Account temporarily locked"
                          : "Lockout period ended"
                        : authError.code === "account_disabled"
                          ? "Account disabled"
                          : authError.code === "network_error"
                            ? "Connection issue"
                            : authError.code === "too_many_requests"
                              ? "Too many sign-in attempts"
                              : "Unable to sign in"}
                    </p>

                    <p>
                      {authError.code === "account_locked" && !isLocked && wasLockedRecently
                        ? "You can try signing in again now."
                        : authError.message}
                    </p>

                    {authError.code === "account_disabled" && (
                      <div className={styles.bannerActions}>
                        <a
                          href="mailto:support@retara.health"
                          className={styles.inlineActionLink}
                        >
                          Contact support
                        </a>
                      </div>
                    )}

                    {authError.retryable && (
                      <div className={styles.bannerActions}>
                        <button
                          type="button"
                          onClick={() => void submitCredentials()}
                          className={styles.inlineActionBtn}
                          disabled={isBusy}
                        >
                          Try again
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                {authError.code === "account_locked" && isLocked && (
                  <>
                    <div className={styles.lockProgressHeader}>
                      <span>Sign-in unlocks in</span>
                      <span>{formatCountdown(lockSecondsLeft)}</span>
                    </div>
                    <div className={styles.lockTrack} aria-hidden="true">
                      <m.div
                        className={styles.lockBar}
                        initial={false}
                        animate={{ scaleX: lockRatio }}
                        transition={{
                          duration: prefersReducedMotion ? 0 : 0.9,
                          ease: "linear",
                        }}
                      />
                    </div>
                  </>
                )}
              </m.div>
            )}
          </AnimatePresence>

          <form onSubmit={handleSubmit} className={styles.form} noValidate>
            <m.div {...staggerItem(1)}>
              <AuthField
                id="login-identifier"
                name="identifier"
                label="Username or email"
                type="text"
                value={identifier}
                onChange={handleIdentifierChange}
                placeholder="you@example.com or username"
                autoComplete="username"
                disabled={isBusy}
                error={fieldErrors.identifier}
                inputRef={identifierRef}
              />
            </m.div>

            <m.div {...staggerItem(2)}>
              <AuthField
                id="login-password"
                name="password"
                label="Password"
                type="password"
                value={password}
                onChange={handlePasswordChange}
                placeholder="Enter your password"
                autoComplete="current-password"
                disabled={isBusy}
                error={fieldErrors.password}
                inputRef={passwordRef}
                enablePasswordToggle
              />
            </m.div>

            <m.div {...staggerItem(3)} className={styles.optionsRow}>
              <label className={styles.checkboxLabel}>
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(event) => setRememberMe(event.target.checked)}
                  disabled={isBusy}
                  className={styles.checkboxInput}
                />
                <span>Remember me</span>
              </label>

              <Link href="/forgot-password" className={styles.forgotLink}>
                Forgot password?
              </Link>
            </m.div>

            <m.div {...staggerItem(4)}>
              <m.button
                type="submit"
                disabled={isBusy || isLocked}
                aria-busy={status === "submitting"}
                whileHover={
                  !isBusy && !isLocked && !prefersReducedMotion
                    ? { scale: 1.008 }
                    : undefined
                }
                whileTap={
                  !isBusy && !isLocked && !prefersReducedMotion
                    ? { scale: 0.985 }
                    : undefined
                }
                transition={{ duration: 0.14, ease: "easeOut" }}
                className={[
                  styles.submitBtn,
                  status !== "idle" ? styles.submitBtnCentered : "",
                  status === "success" ? styles.submitBtnSuccess : "",
                ]
                  .filter(Boolean)
                  .join(" ")}
              >
                {status === "submitting" ? (
                  <>
                    <svg
                      width="18"
                      height="18"
                      viewBox="0 0 24 24"
                      fill="none"
                      className={styles.spinner}
                      aria-hidden="true"
                    >
                      <circle
                        cx="12"
                        cy="12"
                        r="9"
                        stroke="currentColor"
                        strokeWidth="2.5"
                        opacity="0.25"
                      />
                      <path
                        d="M21 12A9 9 0 0012 3"
                        stroke="currentColor"
                        strokeWidth="2.5"
                        strokeLinecap="round"
                      />
                    </svg>
                    <span>Signing in...</span>
                  </>
                ) : status === "success" ? (
                  <>
                    <svg
                      width="18"
                      height="18"
                      viewBox="0 0 24 24"
                      fill="none"
                      aria-hidden="true"
                    >
                      <path
                        d="M5 13L9.5 17.5L19 8"
                        stroke="currentColor"
                        strokeWidth="2.25"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                    <span>Signed in</span>
                  </>
                ) : isLocked ? (
                  <>
                    <span>Sign-in locked ({formatCountdown(lockSecondsLeft)})</span>
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      aria-hidden="true"
                    >
                      <rect
                        x="5"
                        y="11"
                        width="14"
                        height="9"
                        rx="2"
                        stroke="currentColor"
                        strokeWidth="1.75"
                      />
                      <path
                        d="M8.5 11V8C8.5 6.07 10.07 4.5 12 4.5C13.93 4.5 15.5 6.07 15.5 8V11"
                        stroke="currentColor"
                        strokeWidth="1.75"
                        strokeLinecap="round"
                      />
                    </svg>
                  </>
                ) : (
                  <>
                    <span>Sign in</span>
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 16 16"
                      fill="none"
                      aria-hidden="true"
                    >
                      <path
                        d="M3.5 8H12.5M12.5 8L8.5 4M12.5 8L8.5 12"
                        stroke="currentColor"
                        strokeWidth="1.75"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  </>
                )}
              </m.button>
            </m.div>
          </form>

          <m.div {...staggerItem(5)}>
            <div className={styles.divider} />
            <p className={styles.switchPrompt}>
              New to Retara?{" "}
              <Link href="/signup" className={styles.switchLink}>
                Create an account
              </Link>
            </p>
            <p className={styles.teamNote}>
              Clinic and pharmacy teams: use your invited work email.
            </p>
          </m.div>
        </m.div>
      </LazyMotion>
    </MotionConfig>
  );
}
