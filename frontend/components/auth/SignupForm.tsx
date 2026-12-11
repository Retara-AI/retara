"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AnimatePresence,
  LazyMotion,
  MotionConfig,
  domAnimation,
  m,
  useReducedMotion,
} from "motion/react";
import { registerAccount, type AuthError } from "@/lib/api/auth";
import { AuthField } from "./AuthField";
import styles from "./AuthForm.module.css";

interface SignupFieldErrors {
  fullName?: string;
  email?: string;
  password?: string;
  terms?: string;
}

type SignupStatus = "idle" | "submitting" | "success";

export function SignupForm() {
  const prefersReducedMotion = useReducedMotion();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);

  const [status, setStatus] = useState<SignupStatus>("idle");
  const [successEmail, setSuccessEmail] = useState("");
  const [fieldErrors, setFieldErrors] = useState<SignupFieldErrors>({});
  const [formError, setFormError] = useState<AuthError | null>(null);
  const [errorTriggerCount, setErrorTriggerCount] = useState(0);

  const fullNameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const passwordRef = useRef<HTMLInputElement>(null);
  const termsRef = useRef<HTMLInputElement>(null);
  const alertRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (formError && alertRef.current) {
      alertRef.current.focus();
    }
  }, [formError, errorTriggerCount]);

  const hasMinLength = password.length >= 12;
  const hasNumber = /\d/.test(password);
  const hasSymbol = /[^A-Za-z0-9\s]/.test(password);

  const isBusy = status === "submitting" || status === "success";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isBusy) return;

    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();
    const nextErrors: SignupFieldErrors = {};

    if (!trimmedName) {
      nextErrors.fullName = "Full name is required.";
    }
    if (!trimmedEmail) {
      nextErrors.email = "Email address is required.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!password) {
      nextErrors.password = "Password is required.";
    } else if (!hasMinLength || !hasNumber || !hasSymbol) {
      nextErrors.password =
        "Use at least 12 characters, including a number and a symbol.";
    }

    if (!acceptedTerms) {
      nextErrors.terms = "Please agree to the Terms of service and Privacy policy.";
    }

    if (
      nextErrors.fullName ||
      nextErrors.email ||
      nextErrors.password ||
      nextErrors.terms
    ) {
      setFieldErrors(nextErrors);
      if (nextErrors.fullName) fullNameRef.current?.focus();
      else if (nextErrors.email) emailRef.current?.focus();
      else if (nextErrors.password) passwordRef.current?.focus();
      else termsRef.current?.focus();
      return;
    }

    setFieldErrors({});
    setFormError(null);
    setStatus("submitting");

    const result = await registerAccount({
      full_name: trimmedName,
      email: trimmedEmail,
      password,
      terms_accepted: acceptedTerms,
      privacy_accepted: acceptedTerms,
    });

    if (result.ok) {
      setSuccessEmail(result.email || trimmedEmail);
      setStatus("success");
      return;
    }

    setStatus("idle");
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
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.24, ease: "easeOut" }}
        >
          <m.div {...staggerItem(0)}>
            <p className={styles.eyebrow}>Welcome to Retara</p>
            <h1 className={styles.heading}>Create your account</h1>
            <p className={styles.subtitle}>
              A little care today. A clearer tomorrow.
            </p>
          </m.div>

          <AnimatePresence mode="wait">
            {formError && (
              <m.div
                key={`signup-err-${errorTriggerCount}`}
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
                  <p className={styles.bannerTitle}>Unable to create account</p>
                  <p>{formError.message}</p>
                </div>
              </m.div>
            )}
          </AnimatePresence>

          {status === "success" ? (
            <m.div
              {...staggerItem(1)}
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
                  We sent a verification link to <strong>{successEmail}</strong>.
                  Open it to activate your patient account. The link expires in
                  24 hours.
                </p>
                <div className={styles.bannerActions}>
                  <Link href="/login" className={styles.inlineActionLink}>
                    Back to sign in
                  </Link>
                </div>
              </div>
            </m.div>
          ) : (
          <form onSubmit={handleSubmit} className={styles.form} noValidate>
            <m.div {...staggerItem(1)}>
              <AuthField
                id="signup-fullname"
                name="fullName"
                label="Full name"
                type="text"
                value={fullName}
                onChange={(value) => {
                  setFullName(value);
                  if (fieldErrors.fullName) {
                    setFieldErrors((prev) => ({ ...prev, fullName: undefined }));
                  }
                }}
                placeholder="Alex Morgan"
                autoComplete="name"
                disabled={isBusy}
                error={fieldErrors.fullName}
                inputRef={fullNameRef}
              />
            </m.div>

            <m.div {...staggerItem(2)}>
              <AuthField
                id="signup-email"
                name="email"
                label="Email address"
                type="email"
                value={email}
                onChange={(value) => {
                  setEmail(value);
                  if (fieldErrors.email) {
                    setFieldErrors((prev) => ({ ...prev, email: undefined }));
                  }
                }}
                placeholder="you@example.com"
                autoComplete="email"
                disabled={isBusy}
                error={fieldErrors.email}
                inputRef={emailRef}
              />
            </m.div>

            <m.div {...staggerItem(3)}>
              <AuthField
                id="signup-password"
                name="password"
                label="Password"
                type="password"
                value={password}
                onChange={(value) => {
                  setPassword(value);
                  if (fieldErrors.password) {
                    setFieldErrors((prev) => ({ ...prev, password: undefined }));
                  }
                }}
                placeholder="Create a strong password"
                autoComplete="new-password"
                disabled={isBusy}
                error={fieldErrors.password}
                hint="At least 12 characters, including a number and symbol."
                inputRef={passwordRef}
                enablePasswordToggle
              />

              {password.length > 0 && (
                <ul className={styles.ruleList} aria-label="Password requirements">
                  <li
                    className={`${styles.ruleItem} ${
                      hasMinLength ? styles.ruleItemMet : ""
                    }`}
                  >
                    <span aria-hidden="true">{hasMinLength ? "✓" : "•"}</span>
                    <span>12+ characters</span>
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
            </m.div>

            <m.div {...staggerItem(4)}>
              <label className={`${styles.checkboxLabel} ${styles.checkboxLabelTop}`}>
                <input
                  ref={termsRef}
                  type="checkbox"
                  checked={acceptedTerms}
                  onChange={(event) => {
                    setAcceptedTerms(event.target.checked);
                    if (fieldErrors.terms) {
                      setFieldErrors((prev) => ({ ...prev, terms: undefined }));
                    }
                  }}
                  disabled={isBusy}
                  aria-invalid={Boolean(fieldErrors.terms)}
                  className={styles.checkboxInput}
                />
                <span>
                  I agree to the{" "}
                  <Link href="/signup#terms" className={styles.inlineActionLink}>
                    Terms of service
                  </Link>{" "}
                  and{" "}
                  <Link href="/signup#privacy" className={styles.inlineActionLink}>
                    Privacy policy
                  </Link>
                  .
                </span>
              </label>
              {fieldErrors.terms && (
                <p role="alert" className={styles.fieldError}>
                  {fieldErrors.terms}
                </p>
              )}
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
                    <span>Creating account...</span>
                  </>
                ) : (
                  <>
                    <span>Create account</span>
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
          )}

          <m.div {...staggerItem(6)}>
            <div className={styles.divider} />
            <p className={styles.switchPrompt}>
              Already have an account?{" "}
              <Link href="/login" className={styles.switchLink}>
                Sign in
              </Link>
            </p>
          </m.div>
        </m.div>
      </LazyMotion>
    </MotionConfig>
  );
}
