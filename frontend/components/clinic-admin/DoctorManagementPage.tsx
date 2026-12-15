"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  listClinicDoctors,
  type ClinicDoctorRecord,
  type ClinicDoctorsSummary,
  type ClinicDoctorStatusFilter,
  type ClinicInfo,
} from "@/lib/api/clinic";
import { ClinicAdminShell } from "./ClinicAdminShell";
import { OnboardDoctorModal } from "./OnboardDoctorModal";
import styles from "./ClinicAdminShell.module.css";

const PAGE_SIZE = 10;

function formatCount(value: number): string {
  return String(value).padStart(2, "0");
}

function formatSlotSummary(slotStart: string, slotEnd: string): string {
  const start = new Date(slotStart);
  const end = new Date(slotEnd);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return `${slotStart} – ${slotEnd}`;
  }
  const datePart = start.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
  const startTime = start.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
  const endTime = end.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
  return `${datePart} · ${startTime}–${endTime}`;
}

function getAccountStatus(doctor: ClinicDoctorRecord): {
  label: string;
  className: string;
} {
  if (!doctor.is_active || !doctor.user_is_active) {
    return { label: "Inactive", className: styles.statusInactive };
  }
  if (doctor.must_change_password) {
    return { label: "Pending password change", className: styles.statusPending };
  }
  return { label: "Active", className: styles.statusActive };
}

export function DoctorManagementPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get("q") ?? "";

  const [clinic, setClinic] = useState<ClinicInfo | null>(null);
  const [summary, setSummary] = useState<ClinicDoctorsSummary | null>(null);
  const [doctors, setDoctors] = useState<ClinicDoctorRecord[]>([]);
  const [totalMatching, setTotalMatching] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrevious, setHasPrevious] = useState(false);

  const [searchInput, setSearchInput] = useState(initialQuery);
  const [debouncedSearch, setDebouncedSearch] = useState(initialQuery);
  const [specialtyFilter, setSpecialtyFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<ClinicDoctorStatusFilter>("");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successBanner, setSuccessBanner] = useState<string | null>(null);

  const [onboardOpen, setOnboardOpen] = useState(false);
  const [selectedDoctor, setSelectedDoctor] = useState<ClinicDoctorRecord | null>(
    null
  );

  const requestSeqRef = useRef(0);
  const detailsCloseBtnRef = useRef<HTMLButtonElement>(null);
  const detailsPreviousFocusRef = useRef<HTMLElement | null>(null);

  // Debounce search query changes cleanly
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput);
      setPage(1);
    }, 220);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchRoster = useCallback(async () => {
    const seq = ++requestSeqRef.current;
    setLoading(true);
    setErrorMessage(null);

    const res = await listClinicDoctors({
      q: debouncedSearch,
      specialty: specialtyFilter,
      status: statusFilter,
      page,
    });

    if (seq !== requestSeqRef.current) {
      return;
    }

    if (res.ok) {
      setClinic(res.clinic);
      setSummary(res.summary);
      setDoctors(res.results);
      setTotalMatching(res.count);
      setHasNext(Boolean(res.next));
      setHasPrevious(Boolean(res.previous));
      setLoading(false);
      return;
    }

    if (res.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }

    // Clear stale counts on error
    setSummary(null);
    setDoctors([]);
    setTotalMatching(0);
    setHasNext(false);
    setHasPrevious(false);
    setErrorMessage(res.error.message);
    setLoading(false);
  }, [debouncedSearch, specialtyFilter, statusFilter, page, router]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void fetchRoster();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [fetchRoster]);

  // Manage focus and Escape for the read-only Doctor Details dialog
  useEffect(() => {
    if (!selectedDoctor) return;

    detailsPreviousFocusRef.current = document.activeElement as HTMLElement | null;
    const frame = window.requestAnimationFrame(() => {
      detailsCloseBtnRef.current?.focus();
    });

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        setSelectedDoctor(null);
      }
    }
    window.addEventListener("keydown", onKeyDown);

    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("keydown", onKeyDown);
      detailsPreviousFocusRef.current?.focus();
    };
  }, [selectedDoctor]);

  function handleResetFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setSpecialtyFilter("");
    setStatusFilter("");
    setPage(1);
  }

  function handleDoctorCreated(_doctor: ClinicDoctorRecord, message: string) {
    setOnboardOpen(false);
    setSuccessBanner(message);
    setPage(1);
    void fetchRoster();
  }

  const clinicHeading = clinic?.name
    ? `${clinic.name.toUpperCase()} · CLINIC ADMIN`
    : "CLINIC WORKSPACE · CLINIC ADMIN";
  const hasActiveFilters = Boolean(
    searchInput.trim() || specialtyFilter || statusFilter
  );
  const totalPages = Math.max(1, Math.ceil(totalMatching / PAGE_SIZE));
  const specialtyOptions = summary?.specialties ?? [];

  return (
    <ClinicAdminShell
      breadcrumb="Doctors"
      clinicName={clinic?.name}
      searchValue={searchInput}
      onSearchChange={setSearchInput}
    >
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>{clinicHeading}</p>
          <h1 className={styles.pageTitle}>Your clinical team</h1>
          <p className={styles.pageSubtitle}>
            Manage access, availability, and specialist profiles in one place.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setOnboardOpen(true)}
          className={styles.primaryBtn}
        >
          + Onboard doctor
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

      {errorMessage && (
        <div role="alert" className={styles.errorBanner}>
          <span>{errorMessage}</span>
          <button
            type="button"
            onClick={() => void fetchRoster()}
            className={styles.retryBtn}
          >
            Retry
          </button>
        </div>
      )}

      <section className={styles.kpiGrid} aria-label="Doctor team summary">
        <article className={styles.card}>
          <p className={styles.kpiLabel}>Total doctors</p>
          <p className={styles.kpiValue}>
            {loading || !summary ? "—" : formatCount(summary.total_doctors)}
          </p>
          <p className={summary ? styles.kpiCaption : styles.kpiCaptionMuted}>
            {summary
              ? summary.specialties_count > 0
                ? `Across ${summary.specialties_count} ${
                    summary.specialties_count === 1 ? "specialty" : "specialties"
                  }`
                : "No specialties recorded yet"
              : loading
                ? "Loading roster..."
                : "Unavailable"}
          </p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Active accounts</p>
          <p className={styles.kpiValue}>
            {loading || !summary ? "—" : formatCount(summary.active_accounts)}
          </p>
          <p className={summary ? styles.kpiCaption : styles.kpiCaptionMuted}>
            {summary
              ? "Active in your clinic roster"
              : loading
                ? "Loading roster..."
                : "Unavailable"}
          </p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Pending password change</p>
          <p className={styles.kpiValue}>
            {loading || !summary
              ? "—"
              : formatCount(summary.pending_password_change)}
          </p>
          <p className={styles.kpiCaptionMuted}>
            {summary
              ? "First-login password change required"
              : loading
                ? "Loading roster..."
                : "Unavailable"}
          </p>
        </article>

        <article className={styles.card}>
          <p className={styles.kpiLabel}>Consultations this month</p>
          <p className={styles.kpiValuePlanned}>Unavailable</p>
          <p className={styles.kpiCaptionMuted}>
            Planned for Sprint 2 appointments
          </p>
        </article>
      </section>

      <section className={styles.directoryCard} aria-label="Doctor roster">
        <div className={styles.directoryTop}>
          <div className={styles.directoryHeadingRow}>
            <div className={styles.directoryTitleGroup}>
              <h2 className={styles.directoryTitle}>Doctor roster</h2>
              {summary && !loading && (
                <span className={styles.directoryCount}>
                  {hasActiveFilters
                    ? `Showing ${totalMatching} of ${summary.total_doctors} doctors`
                    : `${summary.total_doctors} ${
                        summary.total_doctors === 1 ? "doctor" : "doctors"
                      }`}
                </span>
              )}
            </div>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={handleResetFilters}
                className={styles.resetFiltersBtn}
              >
                Reset filters
              </button>
            )}
          </div>

          <div className={styles.directoryControls}>
            <div className={styles.searchInputWrap}>
              <span className={styles.searchInputIcon} aria-hidden="true">
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none">
                  <circle cx="7" cy="7" r="4.8" stroke="currentColor" strokeWidth="1.4" />
                  <path d="M10.8 10.8L14 14" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
                </svg>
              </span>
              <input
                type="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search by name, specialty, or email"
                aria-label="Search doctors by name, specialty, or email"
                className={styles.directorySearch}
              />
            </div>

            <div className={styles.filterGroup}>
              <select
                value={specialtyFilter}
                onChange={(e) => {
                  setSpecialtyFilter(e.target.value);
                  setPage(1);
                }}
                aria-label="Filter by specialty"
                className={styles.filterSelect}
              >
                <option value="">All specialties</option>
                {specialtyOptions.map((spec) => (
                  <option key={spec} value={spec}>
                    {spec}
                  </option>
                ))}
              </select>

              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value as ClinicDoctorStatusFilter);
                  setPage(1);
                }}
                aria-label="Filter by account status"
                className={styles.filterSelect}
              >
                <option value="">All statuses</option>
                <option value="active">Active</option>
                <option value="pending_password_change">
                  Pending password change
                </option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          </div>
        </div>

        {loading ? (
          <div className={styles.emptyState} aria-busy="true">
            <p className={styles.emptyTitle}>Loading doctor roster...</p>
            <p className={styles.emptyCopy}>
              Fetching specialists linked to your clinic.
            </p>
          </div>
        ) : errorMessage ? (
          <div className={styles.emptyState}>
            <p className={styles.emptyTitle}>Could not load doctor roster</p>
            <p className={styles.emptyCopy}>{errorMessage}</p>
            <button
              type="button"
              onClick={() => void fetchRoster()}
              className={styles.primaryBtn}
            >
              Retry
            </button>
          </div>
        ) : doctors.length === 0 ? (
          <div className={styles.emptyState}>
            <p className={styles.emptyTitle}>
              {hasActiveFilters
                ? "No matching doctors found"
                : "No doctors onboarded yet"}
            </p>
            <p className={styles.emptyCopy}>
              {hasActiveFilters
                ? "Try adjusting your search query or resetting the specialty and status filters."
                : "Click + Onboard doctor to create a doctor account and email temporary login credentials."}
            </p>
            {hasActiveFilters ? (
              <button
                type="button"
                onClick={handleResetFilters}
                className={styles.secondaryBtn}
              >
                Reset filters
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setOnboardOpen(true)}
                className={styles.primaryBtn}
              >
                + Onboard doctor
              </button>
            )}
          </div>
        ) : (
          <>
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Doctor</th>
                    <th>Specialty</th>
                    <th>Schedule</th>
                    <th>Account</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {doctors.map((doctor) => {
                    const accountStatus = getAccountStatus(doctor);
                    const slotCount = doctor.availability.length;
                    const firstSlot = doctor.availability[0];

                    return (
                      <tr key={doctor.id}>
                        <td>
                          <p className={styles.doctorName}>
                            {doctor.full_name || doctor.username}
                          </p>
                          <p className={styles.doctorMeta}>{doctor.email}</p>
                        </td>
                        <td>
                          {doctor.specialty ? (
                            <span>{doctor.specialty}</span>
                          ) : (
                            <span className={styles.mutedCell}>Not set</span>
                          )}
                        </td>
                        <td>
                          {slotCount === 0 ? (
                            <span className={styles.mutedCell}>Not set</span>
                          ) : (
                            <div>
                              <p className={styles.schedulePrimary}>
                                {slotCount} {slotCount === 1 ? "slot" : "slots"}
                              </p>
                              {firstSlot && (
                                <p className={styles.scheduleMeta}>
                                  {formatSlotSummary(
                                    firstSlot.slot_start,
                                    firstSlot.slot_end
                                  )}
                                </p>
                              )}
                            </div>
                          )}
                        </td>
                        <td>
                          <span className={accountStatus.className}>
                            {accountStatus.label}
                          </span>
                        </td>
                        <td>
                          <button
                            type="button"
                            onClick={() => setSelectedDoctor(doctor)}
                            className={styles.actionBtn}
                          >
                            View details
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {(hasNext || hasPrevious) && (
              <div className={styles.paginationBar}>
                <span className={styles.paginationText}>
                  Page {page} of {totalPages} · {totalMatching} matching{" "}
                  {totalMatching === 1 ? "doctor" : "doctors"}
                </span>
                <div className={styles.paginationBtns}>
                  <button
                    type="button"
                    disabled={!hasPrevious}
                    onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                    className={styles.pageBtn}
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={!hasNext}
                    onClick={() => setPage((prev) => prev + 1)}
                    className={styles.pageBtn}
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </section>

      {onboardOpen && (
        <OnboardDoctorModal
          onClose={() => setOnboardOpen(false)}
          onCreated={handleDoctorCreated}
        />
      )}

      {selectedDoctor && (
        <div
          className={styles.modalBackdrop}
          role="dialog"
          aria-modal="true"
          aria-labelledby="doctor-details-title"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setSelectedDoctor(null);
            }
          }}
        >
          <div className={styles.modalPanel}>
            <div className={styles.modalHeader}>
              <div>
                <h2 id="doctor-details-title" className={styles.modalTitle}>
                  {selectedDoctor.full_name || selectedDoctor.username}
                </h2>
                <p className={styles.modalSubtitle}>{selectedDoctor.email}</p>
              </div>
              <button
                ref={detailsCloseBtnRef}
                type="button"
                onClick={() => setSelectedDoctor(null)}
                aria-label="Close doctor details"
                className={styles.closeBtn}
              >
                <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                  <path
                    d="M3.5 3.5L12.5 12.5M12.5 3.5L3.5 12.5"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                  />
                </svg>
              </button>
            </div>

            <div className={styles.detailsGrid}>
              <div>
                <p className={styles.detailLabel}>Username</p>
                <p className={styles.detailValue}>@{selectedDoctor.username}</p>
              </div>
              <div>
                <p className={styles.detailLabel}>Account status</p>
                <p className={styles.detailValue}>
                  {getAccountStatus(selectedDoctor).label}
                </p>
              </div>
              <div>
                <p className={styles.detailLabel}>Specialty</p>
                <p className={styles.detailValue}>
                  {selectedDoctor.specialty || "Not set"}
                </p>
              </div>
              <div>
                <p className={styles.detailLabel}>Medical registration number</p>
                <p className={styles.detailValue}>
                  {selectedDoctor.license_number || "Not set"}
                </p>
              </div>
            </div>

            <div>
              <p className={styles.detailLabel}>Availability schedule</p>
              {selectedDoctor.availability.length === 0 ? (
                <p className={styles.detailValue}>Not set</p>
              ) : (
                <ul className={styles.detailSlotsList}>
                  {selectedDoctor.availability.map((slot, index) => (
                    <li
                      key={slot.id ?? `${slot.slot_start}-${index}`}
                      className={styles.detailSlotItem}
                    >
                      {formatSlotSummary(slot.slot_start, slot.slot_end)}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className={styles.limitationNote}>
              Profile editing, account deactivation, and credential resend actions
              are not yet available for Clinic Administrators in Sprint 1.
              Doctors can update their own specialty and schedule from their
              Doctor workspace.
            </div>
          </div>
        </div>
      )}
    </ClinicAdminShell>
  );
}
