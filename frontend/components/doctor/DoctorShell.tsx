"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  getMe,
  logout,
  workspaceSlugForRole,
  type AuthUser,
} from "@/lib/api/auth";
import { RetaraLogo } from "@/components/auth/RetaraLogo";
import styles from "./DoctorShell.module.css";

interface DoctorShellProps {
  breadcrumb: string;
  clinicName?: string;
  children: ReactNode;
}

const NAV_ITEMS = [
  { key: "dashboard", label: "Dashboard", href: "/doctor" },
  { key: "profile", label: "Profile & schedule", href: "/doctor/profile" },
  { key: "availability", label: "Availability slots", href: "/doctor/availability" },
  { key: "consultations", label: "Consultations", href: "/doctor/consultations" },
  { key: "patients", label: "Patients", href: "/doctor/patients" },
  { key: "records", label: "Records", href: "/doctor/records" },
] as const;

function NavIcon({ itemKey }: { itemKey: (typeof NAV_ITEMS)[number]["key"] | "settings" }) {
  switch (itemKey) {
    case "dashboard":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <rect x="2" y="2" width="5" height="5" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
          <rect x="9" y="2" width="5" height="5" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
          <rect x="2" y="9" width="5" height="5" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
          <rect x="9" y="9" width="5" height="5" rx="1.2" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "profile":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <rect x="2.5" y="3" width="11" height="10.5" rx="1.5" stroke="currentColor" strokeWidth="1.4" />
          <path d="M5 1.8V4.2M11 1.8V4.2M2.5 6.2H13.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "availability":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="8" cy="8" r="5.8" stroke="currentColor" strokeWidth="1.4" />
          <path d="M8 4.8V8L10.3 9.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "consultations":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path
            d="M1.8 8C3.3 5.2 5.5 3.8 8 3.8C10.5 3.8 12.7 5.2 14.2 8C12.7 10.8 10.5 12.2 8 12.2C5.5 12.2 3.3 10.8 1.8 8Z"
            stroke="currentColor"
            strokeWidth="1.4"
          />
          <circle cx="8" cy="8" r="2" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "patients":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="8" cy="5.5" r="2.5" stroke="currentColor" strokeWidth="1.4" />
          <path d="M3 13.5C3.8 11 5.7 9.8 8 9.8C10.3 9.8 12.2 11 13 13.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "records":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path d="M4 2.2H10L12.5 4.7V13.8H4V2.2Z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
          <path d="M6 7.5H10.5M6 10.2H10.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "settings":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="8" cy="8" r="2.2" stroke="currentColor" strokeWidth="1.4" />
          <path
            d="M8 1.8V3.2M8 12.8V14.2M1.8 8H3.2M12.8 8H14.2M3.6 3.6L4.6 4.6M11.4 11.4L12.4 12.4M12.4 3.6L11.4 4.6M4.6 11.4L3.6 12.4"
            stroke="currentColor"
            strokeWidth="1.4"
            strokeLinecap="round"
          />
        </svg>
      );
  }
}

export function DoctorShell({
  breadcrumb,
  clinicName,
  children,
}: DoctorShellProps) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  useEffect(() => {
    let active = true;

    async function guard() {
      const me = await getMe({ redirectOn401: true });
      if (!active) return;

      if (!me.ok) {
        router.replace("/login?reason=expired");
        return;
      }

      if (me.user.must_change_password) {
        router.replace("/change-password");
        return;
      }

      if (me.user.role !== "doctor") {
        router.replace(`/dashboard/${workspaceSlugForRole(me.user.role)}`);
        return;
      }

      setUser(me.user);
      setReady(true);
    }

    void guard();

    return () => {
      active = false;
    };
  }, [router]);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    const result = await logout();
    if (result.ok) {
      router.replace("/login");
      return;
    }
    setLoggingOut(false);
  }

  if (!ready || !user) {
    return (
      <div className={styles.loadingPage}>
        <div
          className={styles.loadingBox}
          aria-busy="true"
          aria-label="Loading Doctor workspace"
        >
          <div className={styles.skeletonBar} style={{ width: "55%" }} />
          <div className={styles.skeletonBar} style={{ width: "85%" }} />
          <div className={styles.skeletonBar} style={{ width: "70%" }} />
        </div>
      </div>
    );
  }

  return (
    <div className={styles.shell}>
      <aside
        className={`${styles.sidebar} ${
          mobileNavOpen ? styles.sidebarOpen : ""
        }`}
        aria-label="Doctor navigation"
      >
        <div className={styles.sidebarTop}>
          <div className={styles.brandBlock}>
            <RetaraLogo variant="workspace" href="/doctor" />
            <span className={styles.tagline}>EYE CARE, CONNECTED</span>
          </div>

          <div className={styles.workspaceBadge}>
            <div>
              <p className={styles.workspaceBadgeTitle}>Doctor workspace</p>
              <p className={styles.workspaceBadgeSub}>
                {clinicName || "Clinical workspace"}
              </p>
            </div>
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path
                d="M4 6L8 10L12 6"
                stroke="#64748B"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>

          <nav aria-label="Doctor sections">
            <ul className={styles.navList}>
              {NAV_ITEMS.map((item) => {
                const isActive =
                  item.href === "/doctor"
                    ? pathname === "/doctor"
                    : pathname.startsWith(item.href);
                return (
                  <li key={item.key}>
                    <Link
                      href={item.href}
                      onClick={() => setMobileNavOpen(false)}
                      aria-current={isActive ? "page" : undefined}
                      className={`${styles.navLink} ${
                        isActive ? styles.navLinkActive : ""
                      }`}
                    >
                      <NavIcon itemKey={item.key} />
                      <span>{item.label}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </nav>
        </div>

        <div className={styles.sidebarBottom}>
          <div className={styles.helpCard}>
            <p className={styles.helpTitle}>Here to help</p>
            <p className={styles.helpCopy}>Questions about your care?</p>
            <Link href="/doctor/settings" className={styles.helpLink}>
              Visit help center
              <span aria-hidden="true">↗</span>
            </Link>
          </div>

          <Link
            href="/doctor/settings"
            className={`${styles.navLink} ${
              pathname.startsWith("/doctor/settings") ? styles.navLinkActive : ""
            }`}
          >
            <NavIcon itemKey="settings" />
            <span>Settings</span>
          </Link>

          <p className={styles.footerMeta}>v1.0 · Secure by design</p>
        </div>
      </aside>

      <div className={styles.mainCol}>
        <header className={styles.topbar}>
          <div className={styles.topbarLeft}>
            <button
              type="button"
              className={styles.menuBtn}
              aria-label="Toggle navigation"
              onClick={() => setMobileNavOpen((prev) => !prev)}
            >
              <svg width="18" height="18" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path
                  d="M3 5H17M3 10H17M3 15H17"
                  stroke="currentColor"
                  strokeWidth="1.6"
                  strokeLinecap="round"
                />
              </svg>
            </button>
            <p className={styles.breadcrumb}>
              Doctor / <span className={styles.breadcrumbStrong}>{breadcrumb}</span>
            </p>
          </div>

          <div className={styles.topbarCenter}>
            <div className={styles.topSearchWrap}>
              <span className={styles.topSearchIcon} aria-hidden="true">
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none">
                  <circle cx="7" cy="7" r="4.8" stroke="currentColor" strokeWidth="1.4" />
                  <path d="M10.8 10.8L14 14" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
                </svg>
              </span>
              <input
                type="search"
                placeholder="Search Retara..."
                aria-label="Search Retara"
                className={styles.topSearchInput}
              />
              <span className={styles.kbdHint} aria-hidden="true">⌘K</span>
            </div>
          </div>

          <div className={styles.topbarRight}>
            <button
              type="button"
              className={styles.iconBtn}
              aria-label="Notifications"
              title="Notifications"
            >
              <svg width="17" height="17" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path
                  d="M15 7A5 5 0 0 0 5 7C5 11.5 3 13 3 13H17C17 13 15 11.5 15 7Z"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinejoin="round"
                />
                <path d="M8.6 16A1.6 1.6 0 0 0 11.4 16" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
            </button>

            <div className={styles.profileGroup}>
              <div className={styles.profileText}>
                <span className={styles.profileName}>
                  {user.full_name || user.username}
                </span>
                <span className={styles.profileRole}>Doctor</span>
              </div>
              <button
                type="button"
                onClick={() => void handleLogout()}
                disabled={loggingOut}
                className={styles.signOutBtn}
              >
                {loggingOut ? "Signing out..." : "Sign out"}
              </button>
            </div>
          </div>
        </header>

        <main className={styles.content}>{children}</main>
      </div>
    </div>
  );
}
