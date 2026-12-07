"use client";

import type { ReactNode } from "react";
import { RetaraLogo } from "@/components/auth/RetaraLogo";
import { formatRoleLabel, type AuthUser } from "@/lib/api/auth";
import styles from "./WorkspaceShell.module.css";

interface WorkspaceShellProps {
  breadcrumb: string;
  user: AuthUser | null;
  loading: boolean;
  onLogout: () => void;
  loggingOut: boolean;
  children: ReactNode;
}

/**
 * Shared workspace chrome: top bar with brand, breadcrumb, identity pill and
 * logout button, plus the constrained main content area.
 */
export function WorkspaceShell({
  breadcrumb,
  user,
  loading,
  onLogout,
  loggingOut,
  children,
}: WorkspaceShellProps) {
  return (
    <div className={styles.shell}>
      <header className={styles.header}>
        <div className={styles.headerInner}>
          <div className={styles.brandGroup}>
            <RetaraLogo variant="workspace" href="/dashboard" />
            <span className={styles.breadcrumbDivider} aria-hidden="true" />
            <span className={styles.breadcrumb}>{breadcrumb}</span>
          </div>

          <div className={styles.userActions}>
            {loading ? (
              <div
                className={styles.skeletonIdentity}
                aria-hidden="true"
              />
            ) : user ? (
              <div className={styles.identityPill}>
                <span className={styles.statusDot} aria-hidden="true" />
                <span>
                  Signed in as <strong>{user.username}</strong> (
                  {formatRoleLabel(user.role)})
                </span>
              </div>
            ) : null}

            {!loading && user && (
              <button
                type="button"
                onClick={onLogout}
                disabled={loggingOut}
                aria-busy={loggingOut}
                className={styles.logoutBtn}
              >
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  aria-hidden="true"
                >
                  <path
                    d="M9 21H5A2 2 0 013 19V5A2 2 0 015 3H9M16 17L21 12L16 7M21 12H9"
                    stroke="currentColor"
                    strokeWidth="1.75"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
                <span>{loggingOut ? "Signing out..." : "Log out"}</span>
              </button>
            )}
          </div>
        </div>
      </header>

      <main className={styles.main}>{children}</main>
    </div>
  );
}
