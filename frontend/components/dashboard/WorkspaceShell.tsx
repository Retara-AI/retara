"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import {
  formatRoleLabel,
  getMe,
  getWorkspace,
  logout,
  roleToPath,
  type AuthUser,
  type Workspace,
} from "@/lib/api/auth";
import { RetaraLogo } from "@/components/auth/RetaraLogo";
import styles from "./WorkspaceShell.module.css";

type ShellState = "loading" | "ready" | "forbidden" | "error";

interface WorkspaceShellProps {
  slug: string;
}

export function WorkspaceShell({ slug }: WorkspaceShellProps) {
  const router = useRouter();
  const prefersReducedMotion = useReducedMotion();

  const [state, setState] = useState<ShellState>("loading");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [activeKey, setActiveKey] = useState("dashboard");
  const [loggingOut, setLoggingOut] = useState(false);

  const load = useCallback(async () => {
    setState("loading");
    setErrorMessage("");

    const me = await getMe({ redirectOn401: true });
    if (!me.ok) {
      if (me.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }
      setErrorMessage(me.error.message);
      setState("error");
      return;
    }

    if (me.user.must_change_password) {
      router.replace("/change-password");
      return;
    }

    setUser(me.user);

    const result = await getWorkspace(slug);
    if (result.ok) {
      setWorkspace(result.workspace);
      setActiveKey("dashboard");
      setState("ready");
      return;
    }

    if ("unauthenticated" in result) {
      router.replace("/login?reason=expired");
      return;
    }

    if ("forbidden" in result) {
      setState("forbidden");
      return;
    }

    if ("error" in result) {
      setErrorMessage(result.error.message);
      setState("error");
    }
  }, [router, slug]);

  useEffect(() => {
    let active = true;

    async function run() {
      await load();
      if (!active) return;
    }

    void run();

    return () => {
      active = false;
    };
  }, [load]);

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

  const ownPath = user ? roleToPath(user.role) : null;
  const summary = workspace?.summary ?? [];
  const showingPlannedSection = activeKey !== "dashboard";
  const activeLabel =
    workspace?.navigation.find((item) => item.key === activeKey)?.label ??
    "Dashboard";

  return (
    <LazyMotion features={domAnimation} strict>
      <div className={styles.shell}>
        <header className={styles.header}>
          <div className={styles.headerInner}>
            <div className={styles.brandGroup}>
              <RetaraLogo variant="workspace" href="/dashboard" />
              <span className={styles.breadcrumbDivider} aria-hidden="true" />
              <span className={styles.breadcrumb}>
                {workspace?.title ?? "Workspace"}
              </span>
            </div>

            <div className={styles.userActions}>
              {user ? (
                <>
                  <div className={styles.identityPill}>
                    <span className={styles.statusDot} aria-hidden="true" />
                    <span>
                      Signed in as <strong>{user.username}</strong> (
                      {formatRoleLabel(user.role)})
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleLogout()}
                    disabled={loggingOut}
                    aria-busy={loggingOut}
                    className={styles.logoutBtn}
                  >
                    <span>{loggingOut ? "Signing out..." : "Log out"}</span>
                  </button>
                </>
              ) : (
                <div
                  className={`${styles.skeletonBar} ${styles.skeletonIdentity}`}
                  aria-hidden="true"
                />
              )}
            </div>
          </div>
        </header>

        <main className={styles.main}>
          {state === "loading" && (
            <div
              className={styles.loadingCard}
              aria-busy="true"
              aria-label="Loading workspace"
            >
              <div className={`${styles.skeletonBar} ${styles.skeletonTitle}`} />
              <div className={`${styles.skeletonBar} ${styles.skeletonCopy}`} />
            </div>
          )}

          {state === "error" && (
            <section className={styles.card}>
              <p className={styles.eyebrow}>Workspace</p>
              <h1 className={styles.title}>Unable to load this workspace</h1>
              <div role="alert" className={styles.errorBox}>
                <span>{errorMessage}</span>
                <button
                  type="button"
                  onClick={() => void load()}
                  className={styles.retryBtn}
                >
                  Try again
                </button>
              </div>
            </section>
          )}

          {state === "forbidden" && (
            <section className={styles.card}>
              <p className={styles.eyebrow}>Access denied</p>
              <h1 className={styles.title}>403 — You don’t have access</h1>
              <p className={styles.copy}>
                Your role is{" "}
                <strong>{user ? formatRoleLabel(user.role) : "unknown"}</strong>.
                This workspace belongs to a different role, so the page and the
                workspace API both denied the request.
              </p>
              {ownPath && (
                <Link href={ownPath} className={styles.primaryLink}>
                  Go to my {user ? formatRoleLabel(user.role) : ""} workspace
                </Link>
              )}
            </section>
          )}

          {state === "ready" && workspace && user && (
            <m.div
              className={styles.layout}
              initial={
                prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }
              }
              animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
              transition={{ duration: 0.24, ease: "easeOut" }}
            >
              <nav
                className={styles.sidebar}
                aria-label={`${workspace.role_label} workspace navigation`}
              >
                <p className={styles.navHeading}>Workspace</p>
                <ul className={styles.navList}>
                  {workspace.navigation.map((item) => {
                    const isActive = item.key === activeKey;
                    const isPatientDoctors =
                      slug === "patient" && item.key === "doctors";

                    if (isPatientDoctors) {
                      return (
                        <li key={item.key}>
                          <Link
                            href="/dashboard/patient/doctors"
                            className={styles.navItem}
                          >
                            <span>{item.label}</span>
                          </Link>
                        </li>
                      );
                    }

                    const isPlanned = item.key !== "dashboard";
                    return (
                      <li key={item.key}>
                        <button
                          type="button"
                          onClick={() => setActiveKey(item.key)}
                          aria-current={isActive ? "page" : undefined}
                          className={`${styles.navItem} ${
                            isActive ? styles.navItemActive : ""
                          }`}
                        >
                          <span>{item.label}</span>
                          {isPlanned && (
                            <span className={styles.soonChip} aria-label="Planned for Sprint 2">
                              Soon
                            </span>
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ul>
                <p className={styles.navNote}>
                  Signed in as {formatRoleLabel(user.role)}
                </p>
              </nav>

              <div className={styles.content}>
                <section className={styles.hero}>
                  <p className={styles.eyebrow}>
                    {showingPlannedSection
                      ? "Coming in Sprint 2"
                      : `${workspace.role_label} workspace`}
                  </p>
                  <h1 className={styles.title}>{activeLabel}</h1>
                  <p className={styles.copy}>
                    {showingPlannedSection
                      ? `Nothing is loaded here yet. ${activeLabel} is scheduled for Sprint 2 and will be delivered by its own feature ticket; this shell only reserves the space for it.`
                      : workspace.description}
                  </p>
                </section>

                {activeKey === "dashboard" && (
                  <section
                    className={styles.highlightGrid}
                    aria-label="Workspace summary"
                  >
                    {summary.map((card) => (
                      <article key={card.key} className={styles.card}>
                        <p className={styles.highlightLabel}>{card.label}</p>
                        <p
                          className={`${styles.highlightValue} ${
                            card.status === "planned"
                              ? styles.highlightValueMuted
                              : ""
                          }`}
                        >
                          {card.status === "planned" ? "Coming soon" : card.value}
                        </p>
                        <p className={styles.highlightCaption}>
                          {card.caption}
                        </p>
                      </article>
                    ))}
                  </section>
                )}

                <section className={styles.card}>
                  <h2 className={styles.sectionTitle}>
                    {showingPlannedSection
                      ? "Still to be built"
                      : "What you can do here"}
                  </h2>
                  <ul className={styles.checkList}>
                    {workspace.navigation
                      .filter((item) => item.key !== "dashboard")
                      .map((item) => {
                        const isPatientDoctors =
                          slug === "patient" && item.key === "doctors";
                        return (
                          <li key={item.key} className={styles.checkItem}>
                            <span className={styles.checkDot} aria-hidden="true" />
                            {isPatientDoctors ? (
                              <Link
                                href="/dashboard/patient/doctors"
                                style={{
                                  color: "var(--accent-primary)",
                                  fontWeight: 600,
                                }}
                              >
                                {item.label} &rarr;
                              </Link>
                            ) : (
                              <>
                                {item.label}
                                <span
                                  className={styles.soonChip}
                                  aria-label="Planned for Sprint 2"
                                >
                                  Soon
                                </span>
                              </>
                            )}
                          </li>
                        );
                      })}
                  </ul>
                  <p className={styles.plannedNote}>
                    Every item above is planned for Sprint 2. None of them
                    fetch data yet, so nothing is hidden behind a spinner.
                  </p>
                  <p className={styles.disclaimer}>
                    Preliminary screening only. Retara never provides a medical
                    diagnosis, prescription, or dose. Always consult a qualified
                    eye-care specialist.
                  </p>
                </section>
              </div>
            </m.div>
          )}
        </main>
      </div>
    </LazyMotion>
  );
}
