"use client";

import {
  useState,
  type ClipboardEvent,
  type DragEvent,
  type RefObject,
} from "react";
import { m, useReducedMotion } from "motion/react";
import styles from "./AuthForm.module.css";

interface AuthFieldProps {
  id: string;
  name: string;
  label: string;
  type?: "text" | "email" | "password";
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  autoComplete?: string;
  disabled?: boolean;
  error?: string | string[];
  hint?: string;
  inputRef?: RefObject<HTMLInputElement | null>;
  enablePasswordToggle?: boolean;
  allowClipboard?: boolean;
}

export function AuthField({
  id,
  name,
  label,
  type = "text",
  value,
  onChange,
  placeholder,
  autoComplete,
  disabled = false,
  error,
  hint,
  inputRef,
  enablePasswordToggle = false,
  allowClipboard = false,
}: AuthFieldProps) {
  const [isFocused, setIsFocused] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const prefersReducedMotion = useReducedMotion();

  const isPasswordField = type === "password";
  const shouldBlockClipboard = isPasswordField && !allowClipboard;

  const resolvedType =
    enablePasswordToggle && isPasswordField
      ? showPassword
        ? "text"
        : "password"
      : type;

  function handleBlockClipboard(event: ClipboardEvent<HTMLInputElement>) {
    event.preventDefault();
  }

  function handleBlockDrop(event: DragEvent<HTMLInputElement>) {
    event.preventDefault();
  }

  const errorList = Array.isArray(error)
    ? error.filter((msg) => msg.trim().length > 0)
    : error
      ? [error]
      : [];
  const hasError = errorList.length > 0;

  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;
  const describedBy = [hasError ? errorId : null, hint ? hintId : null]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={styles.fieldGroup}>
      <label htmlFor={id} className={styles.label}>
        {label}
      </label>

      <div className={styles.inputWrap}>
        <m.span
          aria-hidden="true"
          className={styles.focusRing}
          initial={false}
          animate={
            isFocused
              ? prefersReducedMotion
                ? { opacity: 0.25 }
                : { opacity: 0.22, scale: 1 }
              : prefersReducedMotion
                ? { opacity: 0 }
                : { opacity: 0, scale: 0.985 }
          }
          transition={{ duration: 0.16, ease: "easeOut" }}
        />

        <input
          ref={inputRef}
          id={id}
          name={name}
          type={resolvedType}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onFocus={() => setIsFocused(true)}
          onBlur={() => setIsFocused(false)}
          onCopy={shouldBlockClipboard ? handleBlockClipboard : undefined}
          onCut={shouldBlockClipboard ? handleBlockClipboard : undefined}
          onPaste={shouldBlockClipboard ? handleBlockClipboard : undefined}
          onDrop={shouldBlockClipboard ? handleBlockDrop : undefined}
          placeholder={placeholder}
          autoComplete={autoComplete}
          disabled={disabled}
          aria-invalid={hasError}
          aria-describedby={describedBy || undefined}
          className={[
            styles.input,
            enablePasswordToggle ? styles.inputWithToggle : "",
            hasError ? styles.inputInvalid : "",
            disabled ? styles.inputDisabled : "",
          ]
            .filter(Boolean)
            .join(" ")}
        />

        {enablePasswordToggle && (
          <button
            type="button"
            className={styles.toggleBtn}
            onClick={() => setShowPassword((prev) => !prev)}
            disabled={disabled}
            aria-label={showPassword ? "Hide password" : "Show password"}
            aria-pressed={showPassword}
          >
            {showPassword ? (
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
              >
                <path
                  d="M3 3L21 21M10.58 10.58A2 2 0 0013.42 13.42M9.88 5.09A9.77 9.77 0 0112 4.88c5.2 0 9.27 3.85 10.5 7.12a11.7 11.7 0 01-2.55 3.92M6.61 6.61A11.75 11.75 0 001.5 12c1.23 3.27 5.3 7.12 10.5 7.12a9.84 9.84 0 004.39-1.02"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            ) : (
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
              >
                <path
                  d="M1.5 12C2.73 8.73 6.8 4.88 12 4.88C17.2 4.88 21.27 8.73 22.5 12C21.27 15.27 17.2 19.12 12 19.12C6.8 19.12 2.73 15.27 1.5 12Z"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <circle
                  cx="12"
                  cy="12"
                  r="3"
                  stroke="currentColor"
                  strokeWidth="1.75"
                />
              </svg>
            )}
          </button>
        )}
      </div>

      {hasError && (
        errorList.length === 1 ? (
          <p id={errorId} role="alert" className={styles.fieldError}>
            {errorList[0]}
          </p>
        ) : (
          <ul id={errorId} role="alert" className={styles.fieldErrorList}>
            {errorList.map((msg) => (
              <li key={msg} className={styles.fieldError}>
                {msg}
              </li>
            ))}
          </ul>
        )
      )}

      {hint && !hasError && (
        <p id={hintId} className={styles.fieldHint}>
          {hint}
        </p>
      )}
    </div>
  );
}
