"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  AnimatePresence,
  LazyMotion,
  MotionConfig,
  domAnimation,
  m,
  useReducedMotion,
} from "motion/react";
import {
  changePassword,
  getPasswordPolicy,
  logout,
  roleToPath,
  type AuthError,
  type AuthUser,
} from "@/lib/api/auth";
import { AuthField } from "./AuthField";
import styles from "./AuthForm.module.css";

interface ChangePasswordFormProps {
  user: AuthUser;
  initialMinLength: number | null;
}

interface FieldErrors {
  currentPassword?: string[];
  newPassword?: string[];
  confirmPassword?: string[];
}

type FormStatus = "idle" | "submitting" | "success";

export function ChangePasswordForm({
  user,
  initialMinLength,
}: ChangePasswordFormProps) {
  const router = useRouter();
  const prefersReducedMotion = useReducedMotion();

  const [minLength, setMinLength] = useState<number | null>(initialMinLength);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [status, setStatus] = useState<FormStatus>("idle");
  const [loggingOut, setLoggingOut] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<AuthError | null>(null);
  const [errorTriggerCount, setErrorTriggerCount] = useState(0);

  const currentPasswordRef = useRef<HTMLInputElement>(null);
  const newPasswordRef = useRef<HTMLInputElement>(null);
  const confirmPasswordRef = useRef<HTMLInputElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (formError && alertRef.current) {
      alertRef.current.focus();
    }
  }, [formError, errorTriggerCount]);

  useEffect(() => {
    if (minLength !== null) return;
    let active = true;
    void getPasswordPolicy().then((policy) => {
      if (active && policy) {
        setMinLength(policy.min_length);
      }
    });
    return () => {
      active = false;
    };
  }, [minLength]);

  const meetsLength = minLength !== null && newPassword.length >= minLength;
  const differsFromTemporary =
    newPassword.length > 0 && newPassword !== currentPassword;
  const matchesConfirmation =
    confirmPassword.length > 0 && newPassword === confirmPassword;

  const isBusy = status === "submitting" || status === "success" || loggingOut;

  async function submitChange() {
    if (isBusy) return;

    const nextErrors: FieldErrors = {};
    if (!currentPassword) {
      nextErrors.currentPassword = ["Temporary password is required."];
    }
    if (!newPassword) {
      nextErrors.newPassword = ["New password is required."];
    }
    if (!confirmPassword) {
      nextErrors.confirmPassword = ["Please confirm your new password."];
    } else if (newPassword && confirmPassword !== newPassword) {
      nextErrors.confirmPassword = ["Passwords do not match."];
    }

    if (
      nextErrors.currentPassword ||
      nextErrors.newPassword ||
      nextErrors.confirmPassword
    ) {
      setFieldErrors(nextErrors);
      if (nextErrors.currentPassword) currentPasswordRef.current?.focus();
      else if (nextErrors.newPassword) newPasswordRef.current?.focus();
      else confirmPasswordRef.current?.focus();
      return;
    }

    setFieldErrors({});
    setFormError(null);
    setStatus("submitting");

    const result = await changePassword({
      current_password: currentPassword,
      new_password: newPassword,
    });

    if (result.ok) {
      setStatus("success");
      const destination = roleToPath(result.user.role);
      const delay = prefersReducedMotion ? 160 : 480;
      window.setTimeout(() => {
        router.replace(destination);
      }, delay);
      return;
    }

    setStatus("idle");

    if (result.error.code === "password_change_not_required") {
      router.replace(roleToPath(user.role));
      return;
    }

    const serverFieldErrors: FieldErrors = {};
    if (result.fieldErrors?.current_password) {
      serverFieldErrors.currentPassword = result.fieldErrors.current_password;
    }
    if (result.fieldErrors?.new_password) {
      serverFieldErrors.newPassword = result.fieldErrors.new_password;
    }

    if (serverFieldErrors.currentPassword || serverFieldErrors.newPassword) {
      setFieldErrors(serverFieldErrors);
      if (serverFieldErrors.currentPassword) {
        currentPasswordRef.current?.focus();
      } else {
        newPasswordRef.current?.focus();
      }
      return;
    }

    setFormError(result.error);
    setErrorTriggerCount((prev) => prev + 1);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitChange();
  }

  async function handleSignOut() {
    if (isBusy) return;
    setLoggingOut(true);
    const result = await logout();
    if (result.ok) {
      router.replace("/login");
      return;
    }
    setLoggingOut(false);
    setFormError(result.error);
    setErrorTriggerCount((prev) => prev + 1);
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
            <p className={styles.eyebrow}>Account security</p>
            <h1 className={styles.heading}>Create your own password</h1>
            <p className={styles.subtitle}>
              You signed in with a temporary password. Choose your own password
              to continue.
            </p>
          </m.div>

          <m.div
            {...staggerItem(1)}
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
            <div className={styles.bannerContent}>
              <p className={styles.bannerTitle}>
                First sign-in &middot; Action required
              </p>
              <p>
                Signed in as <strong>{user.username}</strong>. Replace your
                temporary password to unlock your workspace.
              </p>
            </div>
          </m.div>

          <AnimatePresence mode="wait">
            {formError && (
              <m.div
                key={`cp-err-${errorTriggerCount}`}
                ref={alertRef}
                tabIndex={-1}
                role="alert"
                aria-live="assertive"
                initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: 0 }}
                animate={
                  prefersReducedMotion
                    ? { opacity: 1 }
                    : { opacity: 1, x: [0, -6, 6, -4, 4, 0] }
                }
                exit={{ opacity: 0 }}
                transition={{ duration: 0.32, ease: "easeOut" }}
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
                <div className={styles.bannerContent}>
                  <p className={styles.bannerTitle}>
                    {formError.code === "too_many_requests"
                      ? "Too many attempts"
                      : formError.code === "network_error"
                        ? "Connection issue"
                        : "Unable to update password"}
                  </p>
                  <p>{formError.message}</p>
                  {formError.retryable && (
                    <div className={styles.bannerActions}>
                      <button
                        type="button"
                        onClick={() => void submitChange()}
                        className={styles.inlineActionBtn}
                        disabled={isBusy}
                      >
                        Try again
                      </button>
                    </div>
                  )}
                </div>
              </m.div>
            )}
          </AnimatePresence>

          <form onSubmit={handleSubmit} className={styles.form} noValidate>
            <m.div {...staggerItem(2)}>
              <AuthField
                id="change-current-password"
                name="currentPassword"
                label="Temporary password"
                type="password"
                value={currentPassword}
                onChange={(val) => {
                  setCurrentPassword(val);
                  if (fieldErrors.currentPassword) {
                    setFieldErrors((prev) => ({
                      ...prev,
                      currentPassword: undefined,
                    }));
                  }
                }}
                placeholder="Enter your temporary password"
                autoComplete="current-password"
                disabled={isBusy}
                error={fieldErrors.currentPassword}
                inputRef={currentPasswordRef}
                enablePasswordToggle
                allowClipboard
              />
            </m.div>

            <m.div {...staggerItem(3)}>
              <AuthField
                id="change-new-password"
                name="newPassword"
                label="New password"
                type="password"
                value={newPassword}
                onChange={(val) => {
                  setNewPassword(val);
                  if (fieldErrors.newPassword || fieldErrors.confirmPassword) {
                    setFieldErrors((prev) => ({
                      ...prev,
                      newPassword: undefined,
                      confirmPassword: undefined,
                    }));
                  }
                }}
                placeholder="Choose a strong password"
                autoComplete="new-password"
                disabled={isBusy}
                error={fieldErrors.newPassword}
                inputRef={newPasswordRef}
                enablePasswordToggle
                allowClipboard
              />

              <ul
                className={styles.ruleList}
                aria-label="New password checklist"
              >
                {minLength !== null && (
                  <li
                    className={`${styles.ruleItem} ${
                      meetsLength ? styles.ruleItemMet : ""
                    }`}
                  >
                    <span aria-hidden="true">{meetsLength ? "✓" : "•"}</span>
                    <span>At least {minLength} characters</span>
                  </li>
                )}
                <li
                  className={`${styles.ruleItem} ${
                    differsFromTemporary ? styles.ruleItemMet : ""
                  }`}
                >
                  <span aria-hidden="true">
                    {differsFromTemporary ? "✓" : "•"}
                  </span>
                  <span>Differs from temporary password</span>
                </li>
                <li
                  className={`${styles.ruleItem} ${
                    matchesConfirmation ? styles.ruleItemMet : ""
                  }`}
                >
                  <span aria-hidden="true">
                    {matchesConfirmation ? "✓" : "•"}
                  </span>
                  <span>Matches confirmation</span>
                </li>
              </ul>
            </m.div>

            <m.div {...staggerItem(4)}>
              <AuthField
                id="change-confirm-password"
                name="confirmPassword"
                label="Confirm new password"
                type="password"
                value={confirmPassword}
                onChange={(val) => {
                  setConfirmPassword(val);
                  if (fieldErrors.confirmPassword) {
                    setFieldErrors((prev) => ({
                      ...prev,
                      confirmPassword: undefined,
                    }));
                  }
                }}
                placeholder="Re-enter your new password"
                autoComplete="new-password"
                disabled={isBusy}
                error={fieldErrors.confirmPassword}
                inputRef={confirmPasswordRef}
                enablePasswordToggle
                allowClipboard
              />
            </m.div>

            <m.div {...staggerItem(5)}>
              <m.button
                type="submit"
                disabled={isBusy}
                aria-busy={status === "submitting"}
                whileHover={
                  !isBusy && !prefersReducedMotion ? { scale: 1.008 } : undefined
                }
                whileTap={
                  !isBusy && !prefersReducedMotion ? { scale: 0.985 } : undefined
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
                    <span>Updating password...</span>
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
                    <span>Password updated</span>
                  </>
                ) : (
                  <>
                    <span>Update password &amp; continue</span>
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

          <m.div {...staggerItem(6)}>
            <div className={styles.divider} />
            <p className={styles.signOutNote}>
              You&apos;ll be signed out of all other sessions.
            </p>
            <button
              type="button"
              onClick={() => void handleSignOut()}
              disabled={isBusy}
              className={styles.secondaryActionBtn}
            >
              {loggingOut ? "Signing out..." : "Sign out"}
            </button>
          </m.div>
        </m.div>
      </LazyMotion>
    </MotionConfig>
  );
}
