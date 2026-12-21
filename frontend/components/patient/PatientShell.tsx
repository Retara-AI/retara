"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  getMe,
  logout,
  roleToPath,
  type AuthUser,
} from "@/lib/api/auth";
import { RetaraLogo } from "@/components/auth/RetaraLogo";
import styles from "./PatientShell.module.css";

interface PatientShellProps {
  breadcrumb: string;
  profileName?: string;
  headerSearchValue?: string;
  onHeaderSearchChange?: (value: string) => void;
  children: ReactNode;
}

const SIDEBAR_ITEMS = [
  { key: "dashboard", label: "Dashboard", href: "/dashboard/patient", live: true },
  { key: "screening", label: "Screening", href: "/dashboard/patient/screening", live: true },
  { key: "records", label: "Records", href: "/dashboard/patient", live: false },
  { key: "doctors", label: "Doctors", href: "/dashboard/patient/doctors", live: true },
  { key: "assistant", label: "AI assistant", href: "/dashboard/patient", live: false, badge: "AI" },
  { key: "pharmacy", label: "Pharmacy", href: "/dashboard/patient", live: false },
  { key: "profile", label: "Profile", href: "/dashboard/patient/profile", live: true },
] as const;

const MOBILE_NAV_ITEMS = [
  { key: "dashboard", label: "Home", href: "/dashboard/patient", live: true },
  { key: "screening", label: "Screen", href: "/dashboard/patient/screening", live: true },
  { key: "records", label: "Records", href: "/dashboard/patient", live: false },
  { key: "doctors", label: "Doctors", href: "/dashboard/patient/doctors", live: true },
  { key: "more", label: "More", href: "/dashboard/patient", live: false },
] as const;

function SidebarIcon({ itemKey }: { itemKey: string }) {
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
    case "screening":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path d="M2.5 5.2V3.5C2.5 2.9 2.9 2.5 3.5 2.5H5.2M10.8 2.5H12.5C13.1 2.5 13.5 2.9 13.5 3.5V5.2M13.5 10.8V12.5C13.5 13.1 13.1 13.5 12.5 13.5H10.8M5.2 13.5H3.5C2.9 13.5 2.5 13.1 2.5 12.5V10.8" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
          <circle cx="8" cy="8" r="2" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "records":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path d="M4 2.2H10L12.5 4.7V13.8H4V2.2Z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
          <path d="M6 7.5H10.5M6 10.2H10.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "profile":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true">
          <circle cx="8" cy="5" r="3" />
          <path d="M2.5 14a5.5 4 0 0 1 11 0" strokeLinecap="round" />
        </svg>
      );
    case "doctors":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="6.2" cy="5.5" r="2.2" stroke="currentColor" strokeWidth="1.4" />
          <path d="M2.2 13.2C2.8 11 4.4 9.8 6.2 9.8C8 9.8 9.6 11 10.2 13.2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
          <circle cx="11.3" cy="6.2" r="1.6" stroke="currentColor" strokeWidth="1.3" />
          <path d="M11.6 9.9C12.8 10.2 13.7 11.2 14.1 12.8" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
        </svg>
      );
    case "assistant":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path d="M2.5 3.5H13.5V11H6.5L3.5 13.5V11H2.5V3.5Z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
          <path d="M5.5 6.8H10.5M5.5 8.8H8.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
    case "pharmacy":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <rect x="4.5" y="2.5" width="7" height="11" rx="3.5" transform="rotate(45 8 8)" stroke="currentColor" strokeWidth="1.4" />
          <path d="M5.7 5.7L10.3 10.3" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "more":
    default:
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="8" cy="8" r="2.2" stroke="currentColor" strokeWidth="1.4" />
          <path d="M8 1.8V3.2M8 12.8V14.2M1.8 8H3.2M12.8 8H14.2M3.6 3.6L4.6 4.6M11.4 11.4L12.4 12.4M12.4 3.6L11.4 4.6M4.6 11.4L3.6 12.4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      );
  }
}

export function PatientShell({
  breadcrumb,
  profileName,
  headerSearchValue,
  onHeaderSearchChange,
  children,
}: PatientShellProps) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [localSearch, setLocalSearch] = useState("");
  const [sprintNotice, setSprintNotice] = useState<string | null>(null);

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

      if (me.user.role !== "patient") {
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
          aria-label="Loading Patient workspace"
        >
          <div className={styles.skeletonBar} style={{ width: "55%" }} />
          <div className={styles.skeletonBar} style={{ width: "85%" }} />
          <div className={styles.skeletonBar} style={{ width: "70%" }} />
        </div>
      </div>
    );
  }

  const effectiveSearch = headerSearchValue ?? localSearch;
  const displayName = (profileName ?? user.full_name) || user.username;

  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar} aria-label="Patient navigation">
        <div className={styles.sidebarTop}>
          <div className={styles.brandBlock}>
            <RetaraLogo variant="workspace" href="/dashboard/patient" />
            <span className={styles.tagline}>EYE CARE, CONNECTED</span>
          </div>

          <div className={styles.workspaceBadge}>
            <div>
              <p className={styles.workspaceBadgeTitle}>Patient workspace</p>
              <p className={styles.workspaceBadgeSub}>Personal account</p>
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

          <nav aria-label="Patient sections">
            <ul className={styles.navList}>
              {SIDEBAR_ITEMS.map((item) => {
                if (item.live) {
                  const isActive = pathname === item.href ||
                    (item.key !== "dashboard" && pathname.startsWith(`${item.href}/`));
                  return (
                    <li key={item.key}>
                      <Link
                        href={item.href}
                        aria-current={isActive ? "page" : undefined}
                        className={`${styles.navLink} ${isActive ? styles.navLinkActive : ""}`}
                      >
                        <SidebarIcon itemKey={item.key} />
                        <span>{item.label}</span>
                      </Link>
                    </li>
                  );
                }

                return (
                  <li key={item.key}>
                    <button
                      type="button"
                      onClick={() =>
                        setSprintNotice(
                          `${item.label} is scheduled for Sprint 2 and is not available yet.`
                        )
                      }
                      className={styles.navLinkBtn}
                    >
                      <span className={styles.navLinkLabel}>
                        <SidebarIcon itemKey={item.key} />
                        <span>{item.label}</span>
                      </span>
                      {"badge" in item && item.badge ? (
                        <span className={styles.aiPill}>{item.badge}</span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          </nav>
        </div>

        <div className={styles.sidebarBottom}>
          <div className={styles.helpCard}>
            <p className={styles.helpTitle}>
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <circle cx="8" cy="8" r="6.5" stroke="#0e7c5b" strokeWidth="1.4" />
                <path
                  d="M6.3 6.2C6.5 5.3 7.2 4.8 8 4.8C8.9 4.8 9.6 5.4 9.6 6.2C9.6 6.9 9.1 7.3 8.4 7.7C8 7.9 7.9 8.2 7.9 8.7"
                  stroke="#0e7c5b"
                  strokeWidth="1.4"
                  strokeLinecap="round"
                />
                <circle cx="8" cy="11" r="0.8" fill="#0e7c5b" />
              </svg>
              <span>Here to help</span>
            </p>
            <p className={styles.helpCopy}>Questions about your care?</p>
            <button
              type="button"
              onClick={() =>
                setSprintNotice(
                  "Help center is scheduled for Sprint 2 and is not available yet."
                )
              }
              className={styles.helpLink}
            >
              Visit help center
              <span aria-hidden="true">↗</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() =>
              setSprintNotice("Account settings are scheduled for Sprint 2.")
            }
            className={styles.navLinkBtn}
          >
            <span className={styles.navLinkLabel}>
              <SidebarIcon itemKey="more" />
              <span>Settings</span>
            </span>
          </button>

          <p className={styles.footerMeta}>v1.0 · Secure by design</p>
        </div>
      </aside>

      <div className={styles.mainCol}>
        <header className={styles.topbar}>
          <div className={styles.topbarLeft}>
            <div className={styles.mobileBrand}>
              <RetaraLogo variant="workspace" href="/dashboard/patient" />
            </div>
            <p className={styles.breadcrumb}>
              Patient / <span className={styles.breadcrumbStrong}>{breadcrumb}</span>
            </p>
          </div>

          <div className={styles.topbarRightCluster}>
            <div className={styles.topbarCenter}>
              <div className={styles.topSearchWrap}>
                <span className={styles.topSearchIcon} aria-hidden="true">
                  <svg width="14" height="14" viewBox="0 0 16 16" fill="none">
                    <circle cx="7" cy="7" r="4.8" stroke="currentColor" strokeWidth="1.4" />
                    <path
                      d="M10.8 10.8L14 14"
                      stroke="currentColor"
                      strokeWidth="1.4"
                      strokeLinecap="round"
                    />
                  </svg>
                </span>
                <input
                  type="search"
                  value={effectiveSearch}
                  onChange={(e) => {
                    const val = e.target.value;
                    if (onHeaderSearchChange) {
                      onHeaderSearchChange(val);
                    } else {
                      setLocalSearch(val);
                    }
                  }}
                  placeholder="Search Retara..."
                  aria-label="Search Retara"
                  className={styles.topSearchInput}
                />
                <span className={styles.kbdHint} aria-hidden="true">
                  ⌘K
                </span>
              </div>
            </div>

            <div className={styles.topbarRight}>
              <button
                type="button"
                className={`${styles.iconBtn} ${styles.mobileOnlyIconBtn}`}
                aria-label="AI assistant"
                title="AI assistant"
                onClick={() =>
                  setSprintNotice("AI assistant is scheduled for Sprint 2 and is not available yet.")
                }
              >
                <svg width="17" height="17" viewBox="0 0 18 18" fill="none" aria-hidden="true">
                  <path
                    d="M3 4H15V12.2H7.2L4 15V12.2H3V4Z"
                    stroke="currentColor"
                    strokeWidth="1.45"
                    strokeLinejoin="round"
                  />
                  <path
                    d="M6.2 7.5H11.8M6.2 9.8H9.5"
                    stroke="currentColor"
                    strokeWidth="1.45"
                    strokeLinecap="round"
                  />
                </svg>
              </button>

              <button
                type="button"
                className={styles.iconBtn}
                aria-label="Notifications"
                title="Notifications"
                onClick={() =>
                  setSprintNotice("Notifications will appear here in Sprint 2.")
                }
              >
                <svg width="17" height="17" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                  <path
                    d="M15 7A5 5 0 0 0 5 7C5 11.5 3 13 3 13H17C17 13 15 11.5 15 7Z"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinejoin="round"
                  />
                  <path
                    d="M8.6 16A1.6 1.6 0 0 0 11.4 16"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                  />
                </svg>
              </button>

              <span className={styles.topbarDivider} aria-hidden="true" />

              <div className={styles.profileGroup}>
                <Link href="/dashboard/patient/profile" className={styles.profileText}
                  aria-label={`${displayName}, Patient profile`}>
                  <span className={styles.profileName}>{displayName}</span>
                  <span className={styles.profileRole}>Patient</span>
                </Link>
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
          </div>
        </header>

        <main className={styles.content}>
          {sprintNotice && (
            <div role="status" className={styles.noticeBanner}>
              <span>{sprintNotice}</span>
              <button
                type="button"
                aria-label="Dismiss notice"
                onClick={() => setSprintNotice(null)}
                className={styles.noticeDismiss}
              >
                ×
              </button>
            </div>
          )}
          {children}
        </main>
      </div>

      <nav className={styles.mobileBottomNav} aria-label="Mobile patient navigation">
        {MOBILE_NAV_ITEMS.map((item) => {
          const isActive =
            item.key === "dashboard"
              ? pathname === "/dashboard/patient"
              : item.key === "screening"
                ? pathname.startsWith("/dashboard/patient/screening")
                : item.key === "doctors"
                  ? pathname.startsWith("/dashboard/patient/doctors")
                  : false;

          if (!item.live) {
            const noticeText =
              item.key === "more"
                ? "Additional patient settings are scheduled for Sprint 2 and are not available yet."
                : `${item.label} is scheduled for Sprint 2 and is not available yet.`;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setSprintNotice(noticeText)}
                className={styles.mobileNavItem}
              >
                <span className={styles.mobileNavIcon}>
                  <SidebarIcon itemKey={item.key} />
                </span>
                <span>{item.label}</span>
              </button>
            );
          }

          return (
            <Link
              key={item.key}
              href={item.href}
              aria-current={isActive ? "page" : undefined}
              className={`${styles.mobileNavItem} ${
                isActive ? styles.mobileNavItemActive : ""
              }`}
            >
              <span
                className={`${styles.mobileNavIcon} ${
                  isActive ? styles.mobileNavIconActive : ""
                }`}
              >
                <SidebarIcon itemKey={item.key} />
              </span>
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
