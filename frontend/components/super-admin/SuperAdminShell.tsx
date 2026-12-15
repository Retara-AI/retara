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
import styles from "./SuperAdminShell.module.css";

interface SuperAdminShellProps {
  breadcrumb: string;
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  children: ReactNode;
}

const NAV_ITEMS = [
  { key: "dashboard", label: "Dashboard", href: "/super-admin" },
  { key: "clinics", label: "Eye clinics", href: "/super-admin/clinics" },
  { key: "pharmacies", label: "Pharmacies", href: "/super-admin/pharmacies" },
  { key: "audit", label: "Audit logs", href: "/super-admin/audit" },
  { key: "settings", label: "System settings", href: "/super-admin/settings" },
] as const;

function NavIcon({ itemKey }: { itemKey: (typeof NAV_ITEMS)[number]["key"] }) {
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
    case "clinics":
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
    case "pharmacies":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <rect
            x="4.5"
            y="2.5"
            width="7"
            height="11"
            rx="3.5"
            transform="rotate(45 8 8)"
            stroke="currentColor"
            strokeWidth="1.4"
          />
          <path d="M5.7 5.7L10.3 10.3" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      );
    case "audit":
      return (
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path
            d="M8 2L13 4.2V7.7C13 10.9 10.9 13.4 8 14.2C5.1 13.4 3 10.9 3 7.7V4.2L8 2Z"
            stroke="currentColor"
            strokeWidth="1.4"
          />
          <path
            d="M5.8 8.1L7.3 9.6L10.4 6.5"
            stroke="currentColor"
            strokeWidth="1.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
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

export function SuperAdminShell({
  breadcrumb,
  searchValue,
  onSearchChange,
  children,
}: SuperAdminShellProps) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [localSearch, setLocalSearch] = useState("");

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

      if (me.user.role !== "super_admin") {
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
          aria-label="Loading Super Admin workspace"
        >
          <div className={styles.skeletonBar} style={{ width: "55%" }} />
          <div className={styles.skeletonBar} style={{ width: "85%" }} />
          <div className={styles.skeletonBar} style={{ width: "70%" }} />
        </div>
      </div>
    );
  }

  const effectiveSearch = searchValue ?? localSearch;

  return (
    <div className={styles.shell}>
      <aside
        className={`${styles.sidebar} ${
          mobileNavOpen ? styles.sidebarOpen : ""
        }`}
        aria-label="Super Admin navigation"
      >
        <div className={styles.sidebarTop}>
          <div className={styles.brandBlock}>
            <RetaraLogo variant="workspace" href="/super-admin" />
            <span className={styles.tagline}>EYE CARE, CONNECTED</span>
          </div>

          <div className={styles.workspaceBadge}>
            <div>
              <p className={styles.workspaceBadgeTitle}>Super admin workspace</p>
              <p className={styles.workspaceBadgeSub}>Platform administration</p>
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

          <nav aria-label="Super admin sections">
            <ul className={styles.navList}>
              {NAV_ITEMS.map((item) => {
                const isActive =
                  item.href === "/super-admin"
                    ? pathname === "/super-admin"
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
            <Link href="/super-admin/settings" className={styles.helpLink}>
              Visit help center
              <span aria-hidden="true">↗</span>
            </Link>
          </div>

          <Link href="/super-admin/settings" className={styles.navLink}>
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
              Super admin / <span className={styles.breadcrumbStrong}>{breadcrumb}</span>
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
                value={effectiveSearch}
                onChange={(e) => {
                  const val = e.target.value;
                  if (onSearchChange) {
                    onSearchChange(val);
                  } else {
                    setLocalSearch(val);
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
                  {user.full_name || "Platform admin"}
                </span>
                <span className={styles.profileRole}>Super admin · @{user.username}</span>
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
