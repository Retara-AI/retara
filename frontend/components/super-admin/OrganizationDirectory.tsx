"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  createSuperAdminAccount,
  type AdminCreatedOrganization,
  type AdminCreatedRole,
  type AuthUser,
} from "@/lib/api/auth";
import { SuperAdminShell } from "./SuperAdminShell";
import styles from "./SuperAdminShell.module.css";

interface CreatedOrgEntry {
  user: AuthUser;
  organization: AdminCreatedOrganization;
}

interface OrganizationDirectoryProps {
  role: AdminCreatedRole;
}

const CONFIG: Record<
  AdminCreatedRole,
  {
    breadcrumb: string;
    title: string;
    subtitle: string;
    ctaLabel: string;
    directoryTitle: string;
    searchPlaceholder: string;
    columnOrgLabel: string;
    emptyTitle: string;
    emptyCopy: string;
    modalTitle: string;
    modalSubtitle: string;
    orgNameLabel: string;
    orgNamePlaceholder: string;
    adminNamePlaceholder: string;
    adminEmailPlaceholder: string;
    submitLabel: string;
    submittingLabel: string;
  }
> = {
  clinic_admin: {
    breadcrumb: "Eye clinics",
    title: "Eye clinics",
    subtitle: "Connect eye clinics and invite their administrators.",
    ctaLabel: "+ Add eye clinic",
    directoryTitle: "Session-created clinics",
    searchPlaceholder: "Search by clinic name, administrator, email, or username...",
    columnOrgLabel: "Clinic",
    emptyTitle: "No clinics added in this session yet",
    emptyCopy:
      "Click + Add eye clinic to create a Clinic Administrator account and email temporary login credentials.",
    modalTitle: "Add eye clinic",
    modalSubtitle: "Connect a clinic and invite its administrator.",
    orgNameLabel: "Clinic name",
    orgNamePlaceholder: "Lahore Eye Clinic",
    adminNamePlaceholder: "Dr. Tariq Mahmood",
    adminEmailPlaceholder: "admin@lahoreeye.local",
    submitLabel: "Create clinic & invite admin",
    submittingLabel: "Creating clinic...",
  },
  pharmacy_user: {
    breadcrumb: "Pharmacies",
    title: "Pharmacy branches",
    subtitle: "Connect dispensing branches and invite their administrators.",
    ctaLabel: "+ Add pharmacy branch",
    directoryTitle: "Session-created pharmacy branches",
    searchPlaceholder: "Search by branch name, administrator, email, or username...",
    columnOrgLabel: "Pharmacy branch",
    emptyTitle: "No pharmacy branches added in this session yet",
    emptyCopy:
      "Click + Add pharmacy branch to create a Pharmacy User account and email temporary login credentials.",
    modalTitle: "Add pharmacy branch",
    modalSubtitle: "Add a dispensing branch and invite its administrator.",
    orgNameLabel: "Pharmacy branch name",
    orgNamePlaceholder: "Vision Pharmacy — Gulberg",
    adminNamePlaceholder: "Ayesha Siddiqui",
    adminEmailPlaceholder: "pharmacy@visioncare.local",
    submitLabel: "Create branch & invite admin",
    submittingLabel: "Creating branch...",
  },
};

function suggestUsername(email: string, fullName: string): string {
  const emailLocal = email.trim().split("@")[0] ?? "";
  const source = emailLocal || fullName.trim();
  const sanitized = source
    .toLowerCase()
    .replace(/[^a-z0-9._-]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return sanitized.slice(0, 150);
}

export function OrganizationDirectory({ role }: OrganizationDirectoryProps) {
  const router = useRouter();
  const cfg = CONFIG[role];

  const [entries, setEntries] = useState<CreatedOrgEntry[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [successBanner, setSuccessBanner] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [orgName, setOrgName] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [usernameEdited, setUsernameEdited] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!modalOpen) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && !submitting) {
        setModalOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [modalOpen, submitting]);

  function openModal() {
    setOrgName("");
    setFullName("");
    setEmail("");
    setUsername("");
    setUsernameEdited(false);
    setFormError(null);
    setModalOpen(true);
  }

  function closeModal() {
    if (submitting) return;
    setModalOpen(false);
  }

  function handleEmailChange(value: string) {
    setEmail(value);
    if (!usernameEdited) {
      setUsername(suggestUsername(value, fullName));
    }
  }

  function handleFullNameChange(value: string) {
    setFullName(value);
    if (!usernameEdited) {
      setUsername(suggestUsername(email, value));
    }
  }

  function handleUsernameChange(value: string) {
    setUsername(value);
    setUsernameEdited(value.trim().length > 0);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const trimmedEmail = email.trim().toLowerCase();
    const trimmedUsername = username.trim();
    const trimmedFullName = fullName.trim();
    const trimmedOrgName = orgName.trim();

    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setFormError("Please enter a valid administrator email address.");
      return;
    }

    if (!trimmedUsername) {
      setFormError("Username is required.");
      return;
    }

    if (!/^[\w.@+-]+$/.test(trimmedUsername)) {
      setFormError(
        "Username may contain only letters, digits, and @ / . / + / - / _ characters."
      );
      return;
    }

    setFormError(null);
    setSubmitting(true);

    const result = await createSuperAdminAccount({
      email: trimmedEmail,
      username: trimmedUsername,
      role,
      full_name: trimmedFullName,
      name: trimmedOrgName,
    });

    setSubmitting(false);

    if (result.ok) {
      setEntries((prev) => [
        { user: result.user, organization: result.organization },
        ...prev,
      ]);
      setModalOpen(false);
      setSuccessBanner(
        `Account created for ${result.user.username}. Temporary credentials were emailed to ${result.user.email}.`
      );
      return;
    }

    if (result.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    setFormError(result.error.message);
  }

  const normalizedSearch = searchQuery.trim().toLowerCase();
  const filteredEntries = entries.filter(({ user, organization }) => {
    if (!normalizedSearch) return true;
    return (
      organization.name.toLowerCase().includes(normalizedSearch) ||
      String(organization.id).includes(normalizedSearch) ||
      user.full_name.toLowerCase().includes(normalizedSearch) ||
      user.email.toLowerCase().includes(normalizedSearch) ||
      user.username.toLowerCase().includes(normalizedSearch)
    );
  });

  return (
    <SuperAdminShell
      breadcrumb={cfg.breadcrumb}
      searchValue={searchQuery}
      onSearchChange={setSearchQuery}
    >
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>RETARA PLATFORM · SUPER ADMIN</p>
          <h1 className={styles.pageTitle}>{cfg.title}</h1>
          <p className={styles.pageSubtitle}>{cfg.subtitle}</p>
        </div>
        <button type="button" onClick={openModal} className={styles.primaryBtn}>
          {cfg.ctaLabel}
        </button>
      </div>

      {successBanner && (
        <div role="status" className={styles.successBanner}>
          <span>{successBanner}</span>
          <button
            type="button"
            aria-label="Dismiss confirmation"
            onClick={() => setSuccessBanner(null)}
            className={styles.bannerDismiss}
          >
            ×
          </button>
        </div>
      )}

      <section className={styles.directoryCard} aria-label={cfg.directoryTitle}>
        <div className={styles.directoryTop}>
          <div className={styles.directoryHeadingRow}>
            <h2 className={styles.directoryTitle}>
              {entries.length} {entries.length === 1 ? "record" : "records"} created in session
            </h2>
          </div>

          <div className={styles.directoryControls}>
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={cfg.searchPlaceholder}
              aria-label={cfg.searchPlaceholder}
              className={styles.directorySearch}
            />
          </div>
        </div>

        {filteredEntries.length === 0 ? (
          <div className={styles.emptyState}>
            <p className={styles.emptyTitle}>
              {entries.length === 0 ? cfg.emptyTitle : "No matching records"}
            </p>
            <p className={styles.emptyCopy}>
              {entries.length === 0
                ? cfg.emptyCopy
                : "Try clearing or adjusting your search query."}
            </p>
            {entries.length === 0 && (
              <button type="button" onClick={openModal} className={styles.primaryBtn}>
                {cfg.ctaLabel}
              </button>
            )}
          </div>
        ) : (
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>{cfg.columnOrgLabel}</th>
                  <th>Administrator</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredEntries.map(({ user, organization }) => (
                  <tr key={`${organization.type}-${organization.id}`}>
                    <td>
                      <p className={styles.orgName}>
                        {organization.name || "Unnamed organization"}
                      </p>
                      <p className={styles.orgCode}>#{organization.id}</p>
                    </td>
                    <td>
                      <p className={styles.adminName}>
                        {user.full_name || user.username}
                      </p>
                      <p className={styles.adminMeta}>
                        {user.email} · @{user.username}
                      </p>
                    </td>
                    <td>
                      <div className={styles.badgeGroup}>
                        <span className={styles.statusActive}>
                          {organization.is_active ? "Active" : "Inactive"}
                        </span>
                        {user.must_change_password && (
                          <span className={styles.statusPending}>
                            Pending password change
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {modalOpen && (
        <div
          className={styles.modalBackdrop}
          role="dialog"
          aria-modal="true"
          aria-labelledby="org-modal-title"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              closeModal();
            }
          }}
        >
          <div className={styles.modalPanel}>
            <div className={styles.modalHeader}>
              <div>
                <h2 id="org-modal-title" className={styles.modalTitle}>
                  {cfg.modalTitle}
                </h2>
                <p className={styles.modalSubtitle}>{cfg.modalSubtitle}</p>
              </div>
              <button
                type="button"
                onClick={closeModal}
                disabled={submitting}
                aria-label="Close modal"
                className={styles.closeBtn}
              >
                ×
              </button>
            </div>

            <form onSubmit={(e) => void handleSubmit(e)} className={styles.form} noValidate>
              {formError && (
                <div role="alert" className={styles.errorAlert}>
                  {formError}
                </div>
              )}

              <div className={styles.field}>
                <label htmlFor="org-name" className={styles.fieldLabel}>
                  {cfg.orgNameLabel}
                </label>
                <input
                  id="org-name"
                  type="text"
                  maxLength={150}
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder={cfg.orgNamePlaceholder}
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="admin-full-name" className={styles.fieldLabel}>
                  Administrator name
                </label>
                <input
                  id="admin-full-name"
                  type="text"
                  maxLength={150}
                  value={fullName}
                  onChange={(e) => handleFullNameChange(e.target.value)}
                  placeholder={cfg.adminNamePlaceholder}
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="admin-email" className={styles.fieldLabel}>
                  Administrator email *
                </label>
                <input
                  id="admin-email"
                  type="email"
                  required
                  maxLength={254}
                  value={email}
                  onChange={(e) => handleEmailChange(e.target.value)}
                  placeholder={cfg.adminEmailPlaceholder}
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="admin-username" className={styles.fieldLabel}>
                  Username *
                </label>
                <input
                  id="admin-username"
                  type="text"
                  required
                  maxLength={150}
                  value={username}
                  onChange={(e) => handleUsernameChange(e.target.value)}
                  placeholder="auto_suggested_username"
                  className={styles.input}
                />
                <span className={styles.fieldHint}>
                  Auto-suggested from email; editable before creating the account.
                </span>
              </div>

              <div className={styles.calloutBox}>
                <p className={styles.calloutTitle}>Secure access from day one</p>
                <p className={styles.calloutCopy}>
                  The administrator receives temporary credentials by email. A
                  password change is required on first login.
                </p>
              </div>

              <div className={styles.modalFooter}>
                <button
                  type="button"
                  onClick={closeModal}
                  disabled={submitting}
                  className={styles.secondaryBtn}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  aria-busy={submitting}
                  className={styles.primaryBtn}
                >
                  {submitting ? cfg.submittingLabel : cfg.submitLabel}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </SuperAdminShell>
  );
}
