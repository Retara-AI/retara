"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  getMe,
  logout,
  roleToPath,
  type AuthUser,
} from "@/lib/api/auth";
import { RetaraLogo } from "@/components/auth/RetaraLogo";
import styles from "./ClinicAdminShell.module.css";

interface ClinicAdminShellProps {
  breadcrumb: string;
  clinicName?: string;
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  children: ReactNode;
}

type NavIconKey =
  | "dashboard"
  | "appointments"
  | "doctors"
  | "settings";

function NavIcon({ itemKey }: { itemKey: NavIconKey }) {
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
    case "appointments":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <rect x="2.2" y="3" width="11.6" height="10.8" rx="1.6" stroke="currentColor" strokeWidth="1.4" />
          <path d="M5.2 1.8V4.2M10.8 1.8V4.2M2.2 6.4H13.8" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "doctors":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="6.2" cy="5.5" r="2.3" stroke="currentColor" strokeWidth="1.4" />
          <path d="M2 13.2C2.7 10.9 4.3 9.8 6.2 9.8C8.1 9.8 9.7 10.9 10.4 13.2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
          <path d="M11 5.2C12.1 5.4 12.9 6.3 12.9 7.4C12.9 8.4 12.2 9.2 11.3 9.5M11.6 10.5C12.9 11 13.8 11.9 14.2 13.2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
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

export function ClinicAdminShell({
  breadcrumb,
  clinicName,
  searchValue,
  onSearchChange,
  children,
}: ClinicAdminShellProps) {
  const router = useRouter();
  const pathname = usePathname();
  const searchInputRef = useRef<HTMLInputElement>(null);

  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [localSearch, setLocalSearch] = useState("");
  const [plannedNotice, setPlannedNotice] = useState<string | null>(null);
  const [notifOpen, setNotifOpen] = useState(false);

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

      if (me.user.role !== "clinic_admin") {
        router.replace(roleToPath(me.user.role));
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

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      } else if (e.key === "Escape") {
        setNotifOpen(false);
        setMobileNavOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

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
          aria-label="Loading Clinic Administrator workspace"
        >
          <div className={styles.skeletonBar} style={{ width: "55%" }} />
          <div className={styles.skeletonBar} style={{ width: "85%" }} />
          <div className={styles.skeletonBar} style={{ width: "70%" }} />
        </div>
      </div>
    );
  }

  const effectiveSearch = searchValue ?? localSearch;
  const isDashboardActive = pathname === "/clinic-admin";
  const isDoctorsActive = pathname.startsWith("/clinic-admin/doctors");

  return (
    <div className={styles.shell}>
      {mobileNavOpen && (
        <div
          className={styles.mobileBackdrop}
          onClick={() => setMobileNavOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`${styles.sidebar} ${
          mobileNavOpen ? styles.sidebarOpen : ""
        }`}
        aria-label="Clinic Administrator navigation"
      >
        <div className={styles.sidebarTop}>
          <div className={styles.brandBlock}>
            <RetaraLogo variant="workspace" href="/clinic-admin" />
            <span className={styles.tagline}>EYE CARE, CONNECTED</span>
          </div>

          <div className={styles.workspaceBadge}>
            <div className={styles.workspaceBadgeText}>
              <p className={styles.workspaceBadgeTitle}>Clinic admin workspace</p>
              <p className={styles.workspaceBadgeSub}>
                {clinicName || "Your clinic"}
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

          <nav aria-label="Clinic admin sections">
            <ul className={styles.navList}>
              <li>
                <Link
                  href="/clinic-admin"
                  onClick={() => {
                    setMobileNavOpen(false);
                    setPlannedNotice(null);
                  }}
                  aria-current={isDashboardActive ? "page" : undefined}
                  className={`${styles.navLink} ${
                    isDashboardActive ? styles.navLinkActive : ""
                  }`}
                >
                  <span className={styles.navLinkInner}>
                    <NavIcon itemKey="dashboard" />
                    <span>Dashboard</span>
                  </span>
                </Link>
              </li>

              <li>
                <button
                  type="button"
                  onClick={() =>
                    setPlannedNotice("Appointments and calendar management are planned for Sprint 2.")
                  }
                  className={`${styles.navLink} ${styles.navLinkPlanned}`}
                  aria-label="Appointments (Planned for Sprint 2)"
                >
                  <span className={styles.navLinkInner}>
                    <NavIcon itemKey="appointments" />
                    <span>Appointments</span>
                  </span>
                  <span className={styles.soonChip}>Soon</span>
                </button>
              </li>

              <li>
                <Link
                  href="/clinic-admin/doctors"
                  onClick={() => {
                    setMobileNavOpen(false);
                    setPlannedNotice(null);
                  }}
                  aria-current={isDoctorsActive ? "page" : undefined}
                  className={`${styles.navLink} ${
                    isDoctorsActive ? styles.navLinkActive : ""
                  }`}
                >
                  <span className={styles.navLinkInner}>
                    <NavIcon itemKey="doctors" />
                    <span>Doctors</span>
                  </span>
                </Link>
              </li>

              <li>
                <button
                  type="button"
                  onClick={() =>
                    setPlannedNotice("Clinic settings management is planned for Sprint 2.")
                  }
                  className={`${styles.navLink} ${styles.navLinkPlanned}`}
                  aria-label="Clinic settings (Planned for Sprint 2)"
                >
                  <span className={styles.navLinkInner}>
                    <NavIcon itemKey="settings" />
                    <span>Clinic settings</span>
                  </span>
                  <span className={styles.soonChip}>Soon</span>
                </button>
              </li>
            </ul>
          </nav>

          {plannedNotice && (
            <div role="status" className={styles.sidebarNotice}>
              {plannedNotice}
            </div>
          )}
        </div>

        <div className={styles.sidebarBottom}>
          <div className={styles.helpCard}>
            <p className={styles.helpTitle}>
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <circle cx="8" cy="8" r="6.5" stroke="#0E7C5B" strokeWidth="1.4" />
                <path d="M6.4 6.2C6.6 5.4 7.3 5 8.1 5C9 5 9.6 5.5 9.6 6.3C9.6 7 9.1 7.4 8.4 7.8C8.1 8 8 8.3 8 8.8" stroke="#0E7C5B" strokeWidth="1.3" strokeLinecap="round" />
                <circle cx="8" cy="11" r="0.7" fill="#0E7C5B" />
              </svg>
              Here to help
            </p>
            <p className={styles.helpCopy}>Questions about your care?</p>
            <button
              type="button"
              onClick={() =>
                setPlannedNotice("The clinic help center will be available in Sprint 2.")
              }
              className={styles.helpBtn}
            >
              Visit help center
              <span aria-hidden="true">↗</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() =>
              setPlannedNotice("Clinic settings management is planned for Sprint 2.")
            }
            className={`${styles.navLink} ${styles.navLinkPlanned}`}
            aria-label="Settings (Planned for Sprint 2)"
          >
            <span className={styles.navLinkInner}>
              <NavIcon itemKey="settings" />
              <span>Settings</span>
            </span>
            <span className={styles.soonChip}>Soon</span>
          </button>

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
              aria-expanded={mobileNavOpen}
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
              Clinic admin / <span className={styles.breadcrumbStrong}>{breadcrumb}</span>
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
                ref={searchInputRef}
                type="search"
                value={effectiveSearch}
                onChange={(e) => {
                  const val = e.target.value;
                  if (onSearchChange) {
                    onSearchChange(val);
                  } else {
                    setLocalSearch(val);
                  }
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !onSearchChange && effectiveSearch.trim()) {
                    router.push(
                      `/clinic-admin/doctors?q=${encodeURIComponent(effectiveSearch.trim())}`
                    );
                  }
                }}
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
              aria-expanded={notifOpen}
              onClick={() => setNotifOpen((prev) => !prev)}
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

            {notifOpen && (
              <div role="status" className={styles.notifPopover}>
                <p className={styles.notifTitle}>Notifications</p>
                <p className={styles.notifCopy}>
                  No notifications right now. Live clinic alerts are planned for Sprint 2.
                </p>
              </div>
            )}

            <div className={styles.profileGroup}>
              <div className={styles.profileText}>
                <span className={styles.profileName}>
                  {user.full_name || user.username}
                </span>
                <span className={styles.profileRole}>
                  Clinic admin · @{user.username}
                </span>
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
