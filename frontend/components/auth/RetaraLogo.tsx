import type { CSSProperties } from "react";
import Link from "next/link";

interface RetaraLogoProps {
  variant?: "auth" | "workspace";
  href?: string;
}

export function RetaraLogo({ variant = "auth", href = "/login" }: RetaraLogoProps) {
  const isExternal = href.startsWith("http://") || href.startsWith("https://");
  const logoStyle: CSSProperties = {
    display: "inline-flex",
    alignItems: "center",
    gap: "10px",
    color: variant === "workspace" ? "var(--ink-primary)" : "var(--accent-primary)",
    fontWeight: 700,
    fontSize: "20px",
    letterSpacing: "-0.02em",
    lineHeight: 1,
    minHeight: "44px",
  };

  const inner = (
    <>
      {variant === "workspace" ? (
        <svg
          width="28"
          height="28"
          viewBox="0 0 28 28"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="M2.5 14C5.2 8.9 9.3 6.5 14 6.5C18.7 6.5 22.8 8.9 25.5 14C22.8 19.1 18.7 21.5 14 21.5C9.3 21.5 5.2 19.1 2.5 14Z"
            stroke="#1040D0"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="14" cy="14" r="4.2" stroke="#1040D0" strokeWidth="2" />
          <circle cx="14" cy="14" r="1.6" fill="#1040D0" />
        </svg>
      ) : (
        <svg
          width="26"
          height="26"
          viewBox="0 0 26 26"
          fill="none"
          aria-hidden="true"
        >
          <circle
            cx="13"
            cy="13"
            r="11"
            stroke="currentColor"
            strokeWidth="1.75"
            opacity="0.35"
          />
          <circle cx="13" cy="13" r="8" fill="currentColor" />
        </svg>
      )}
      <span>retara</span>
    </>
  );

  if (isExternal) {
    return (
      <a href={href} aria-label="Retara home" style={logoStyle}>
        {inner}
      </a>
    );
  }

  return (
    <Link href={href} aria-label="Retara home" style={logoStyle}>
      {inner}
    </Link>
  );
}
