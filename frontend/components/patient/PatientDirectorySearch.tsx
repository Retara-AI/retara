"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  DIRECTORY_PAGE_SIZE,
  searchClinics,
  searchDoctors,
  type DirectorySearchParams,
  type PublicClinic,
  type PublicDoctor,
} from "@/lib/api/search";
import { PatientShell } from "./PatientShell";
import { DoctorResultCard } from "./DoctorResultCard";
import { ClinicResultCard } from "./ClinicResultCard";
import styles from "./PatientDirectorySearch.module.css";

type SearchTab = "doctors" | "clinics";

interface FilterDraft {
  q: string;
  name: string;
  specialty: string;
  city: string;
}

const EMPTY_FILTERS: FilterDraft = {
  q: "",
  name: "",
  specialty: "",
  city: "",
};

function hasActiveFilters(filters: FilterDraft): boolean {
  return Boolean(
    filters.q.trim() ||
    filters.name.trim() ||
    filters.specialty.trim() ||
    filters.city.trim()
  );
}

export function PatientDirectorySearch() {
  const router = useRouter();

  const [activeTab, setActiveTab] = useState<SearchTab>("doctors");
  const [draft, setDraft] = useState<FilterDraft>(EMPTY_FILTERS);
  const [applied, setApplied] = useState<FilterDraft>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);

  const [doctors, setDoctors] = useState<PublicDoctor[]>([]);
  const [clinics, setClinics] = useState<PublicClinic[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrevious, setHasPrevious] = useState(false);

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  const requestSeqRef = useRef(0);

  // Debounce draft filter changes and reset pagination to page 1.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setApplied((prev) => {
        if (
          prev.q === draft.q &&
          prev.name === draft.name &&
          prev.specialty === draft.specialty &&
          prev.city === draft.city
        ) {
          return prev;
        }
        setPage(1);
        return { ...draft };
      });
    }, 250);

    return () => {
      window.clearTimeout(timer);
    };
  }, [draft]);

  // Execute search when tab, applied filters, page, or retry nonce changes.
  useEffect(() => {
    const seq = ++requestSeqRef.current;
    const controller = new AbortController();

    async function runSearch() {
      setLoading(true);
      setErrorMessage(null);

      const params: DirectorySearchParams = {
        q: applied.q,
        name: applied.name,
        specialty: applied.specialty,
        city: applied.city,
        page,
      };

      if (activeTab === "doctors") {
        const result = await searchDoctors(params, controller.signal);
        if (seq !== requestSeqRef.current) return;

        if (result.ok) {
          setDoctors(result.data.results);
          setTotalCount(result.data.count);
          setHasNext(Boolean(result.data.next));
          setHasPrevious(Boolean(result.data.previous));
          setLoading(false);
          return;
        }

        if (result.aborted) return;

        if (result.unauthenticated) {
          router.replace("/login?reason=expired");
          return;
        }

        if (result.invalidPage && page > 1) {
          setPage(1);
          return;
        }

        setErrorMessage(result.error.message);
        setLoading(false);
        return;
      }

      const result = await searchClinics(params, controller.signal);
      if (seq !== requestSeqRef.current) return;

      if (result.ok) {
        setClinics(result.data.results);
        setTotalCount(result.data.count);
        setHasNext(Boolean(result.data.next));
        setHasPrevious(Boolean(result.data.previous));
        setLoading(false);
        return;
      }

      if (result.aborted) return;

      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }

      if (result.invalidPage && page > 1) {
        setPage(1);
        return;
      }

      setErrorMessage(result.error.message);
      setLoading(false);
    }

    void runSearch();

    return () => {
      controller.abort();
    };
  }, [activeTab, applied, page, reloadNonce, router]);

  function handleTabChange(nextTab: SearchTab) {
    if (nextTab === activeTab) return;
    setActiveTab(nextTab);
    setPage(1);
    setErrorMessage(null);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setApplied({ ...draft });
  }

  function handleClearFilters() {
    setDraft(EMPTY_FILTERS);
    setApplied(EMPTY_FILTERS);
    setPage(1);
  }

  function handleViewClinicDoctors(clinicName: string) {
    const nextFilters: FilterDraft = {
      q: clinicName,
      name: "",
      specialty: "",
      city: "",
    };
    setDraft(nextFilters);
    setApplied(nextFilters);
    setPage(1);
    setActiveTab("doctors");
  }

  function updateDraftField(field: keyof FilterDraft, value: string) {
    setDraft((prev) => ({ ...prev, [field]: value }));
  }

  const totalItems = totalCount ?? 0;
  const totalPages = Math.max(1, Math.ceil(totalItems / DIRECTORY_PAGE_SIZE));
  const currentItemsCount = activeTab === "doctors" ? doctors.length : clinics.length;
  const rangeStart = totalItems === 0 ? 0 : (page - 1) * DIRECTORY_PAGE_SIZE + 1;
  const rangeEnd = totalItems === 0 ? 0 : rangeStart + currentItemsCount - 1;
  const filtersActive = hasActiveFilters(draft);

  const countLabel =
    totalCount === null
      ? "Loading..."
      : activeTab === "doctors"
        ? `${totalCount} ${totalCount === 1 ? "specialist" : "specialists"} found`
        : `${totalCount} ${totalCount === 1 ? "clinic" : "clinics"} found`;

  return (
    <PatientShell
      breadcrumb={activeTab === "doctors" ? "Doctors" : "Clinics"}
      headerSearchValue={draft.q}
      onHeaderSearchChange={(val) => updateDraftField("q", val)}
    >
      <div className={styles.headerRow}>
        <div>
          <p className={styles.eyebrow}>PATIENT WORKSPACE</p>
          <h1 className={styles.pageTitle}>
            <span className={styles.desktopTitle}>Find your eye care specialist</span>
            <span className={styles.mobileTitle}>Find your specialist</span>
          </h1>
          <p className={styles.pageSubtitle}>
            <span className={styles.desktopTitle}>
              Expert care. Search active eye-care specialists and clinics across Retara.
            </span>
            <span className={styles.mobileTitle}>
              Expert care, closer to you.
            </span>
          </p>
        </div>

        <div className={styles.headerRight}>
          {!loading && !errorMessage && totalCount !== null && (
            <span className={styles.countBadge} data-testid="search-result-count">
              {countLabel}
            </span>
          )}
        </div>
      </div>

      <div className={styles.tabsRow} role="tablist" aria-label="Search directory type">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "doctors"}
          onClick={() => handleTabChange("doctors")}
          className={`${styles.tabBtn} ${activeTab === "doctors" ? styles.tabBtnActive : ""
            }`}
        >
          Doctors
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "clinics"}
          onClick={() => handleTabChange("clinics")}
          className={`${styles.tabBtn} ${activeTab === "clinics" ? styles.tabBtnActive : ""
            }`}
        >
          Clinics
        </button>
      </div>

      <form
        onSubmit={handleSubmit}
        className={styles.searchBarCard}
        aria-label="Search doctors and clinics"
      >
        <div className={styles.searchInputWrap}>
          <span className={styles.searchIcon} aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 16 16" fill="none">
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
            value={draft.q}
            onChange={(e) => updateDraftField("q", e.target.value)}
            placeholder="Search doctors or clinics"
            aria-label="Search doctors or clinics"
            className={styles.mainSearchInput}
          />
        </div>

        <div className={styles.filterGroup}>
          <label className={styles.filterPill}>
            <span className={styles.filterLabel}>Specialty:</span>
            <input
              type="text"
              value={draft.specialty}
              onChange={(e) => updateDraftField("specialty", e.target.value)}
              placeholder="All"
              aria-label="Filter by specialty"
              className={styles.filterInput}
            />
          </label>

          <label className={styles.filterPill}>
            <span className={styles.filterLabel}>City:</span>
            <input
              type="text"
              value={draft.city}
              onChange={(e) => updateDraftField("city", e.target.value)}
              placeholder="All cities"
              aria-label="Filter by city"
              className={styles.filterInput}
            />
          </label>

          <label
            className={`${styles.filterPill} ${!filtersActive ? styles.filterPillSpanMobile : ""
              }`}
          >
            <span className={styles.filterLabel}>Name:</span>
            <input
              type="text"
              value={draft.name}
              onChange={(e) => updateDraftField("name", e.target.value)}
              placeholder="Any"
              aria-label="Filter by name"
              className={styles.filterInput}
            />
          </label>

          {filtersActive && (
            <button
              type="button"
              onClick={handleClearFilters}
              className={styles.clearBtn}
            >
              Clear
            </button>
          )}
        </div>
      </form>

      <section aria-label="Search results" className={styles.resultsSection}>
        <div className={styles.resultsHeadingRow}>
          <div>
            <h2 className={styles.resultsHeading}>
              {activeTab === "doctors"
                ? "Active eye care specialists"
                : "Active eye care clinics"}
            </h2>
            <p className={styles.resultsSub}>
              {totalItems > 0 && !loading && !errorMessage
                ? `Showing ${rangeStart}–${rangeEnd} of ${totalItems} active ${activeTab === "doctors" ? "specialists" : "clinics"
                }`
                : "Only active verified clinic and doctor accounts are displayed"}
            </p>
          </div>
        </div>

        {errorMessage && (
          <div role="alert" className={styles.errorBanner}>
            <span>{errorMessage}</span>
            <button
              type="button"
              onClick={() => setReloadNonce((n) => n + 1)}
              className={styles.retryBtn}
            >
              Try again
            </button>
          </div>
        )}

        {loading && (
          <div className={styles.cardsGrid} aria-busy="true" aria-label="Loading results">
            {[1, 2, 3].map((idx) => (
              <div key={idx} className={styles.skeletonCard}>
                <div className={styles.skeletonAvatar} />
                <div className={styles.skeletonLineLg} />
                <div className={styles.skeletonLineMd} />
                <div className={styles.skeletonLineSm} />
                <div className={styles.skeletonBtn} />
              </div>
            ))}
          </div>
        )}

        {!loading && !errorMessage && currentItemsCount === 0 && (
          <div className={styles.emptyState}>
            <h3 className={styles.emptyTitle}>
              No active {activeTab === "doctors" ? "specialists" : "clinics"} found
            </h3>
            <p className={styles.emptyCopy}>
              Try adjusting your search keywords, specialty, or city filter to see
              available eye-care providers.
            </p>
            {filtersActive && (
              <button
                type="button"
                onClick={handleClearFilters}
                className={styles.emptyResetBtn}
              >
                Reset all filters
              </button>
            )}
          </div>
        )}

        {!loading && !errorMessage && activeTab === "doctors" && doctors.length > 0 && (
          <div className={styles.cardsGrid} data-testid="doctors-grid">
            {doctors.map((doctor) => (
              <DoctorResultCard key={doctor.id} doctor={doctor} />
            ))}
          </div>
        )}

        {!loading && !errorMessage && activeTab === "clinics" && clinics.length > 0 && (
          <div className={styles.cardsGrid} data-testid="clinics-grid">
            {clinics.map((clinic) => (
              <ClinicResultCard
                key={clinic.id}
                clinic={clinic}
                onViewDoctors={handleViewClinicDoctors}
              />
            ))}
          </div>
        )}

        {!loading && !errorMessage && totalItems > 0 && (
          <nav className={styles.paginationBar} aria-label="Search results pagination">
            <p className={styles.paginationMeta}>
              Page {page} of {totalPages}
            </p>
            <div className={styles.paginationControls}>
              <button
                type="button"
                disabled={!hasPrevious}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className={styles.pageBtn}
              >
                Previous
              </button>

              {Array.from({ length: totalPages }, (_, index) => index + 1).map(
                (pageNumber) => (
                  <button
                    key={pageNumber}
                    type="button"
                    aria-current={pageNumber === page ? "page" : undefined}
                    onClick={() => setPage(pageNumber)}
                    className={`${styles.pageNumberBtn} ${pageNumber === page ? styles.pageNumberBtnActive : ""
                      }`}
                  >
                    {pageNumber}
                  </button>
                )
              )}

              <button
                type="button"
                disabled={!hasNext}
                onClick={() => setPage((p) => p + 1)}
                className={styles.pageBtn}
              >
                Next
              </button>
            </div>
          </nav>
        )}
      </section>

      <aside className={styles.assistanceBanner} aria-label="Care guidance notice">
        <div className={styles.assistanceContent}>
          <strong className={styles.assistanceTitle}>Need guidance?</strong>
          <p className={styles.assistanceCopy}>
            Retara provides preliminary screening support only and never gives a
            diagnosis, prescription, or dose. Consult a qualified eye-care specialist.
          </p>
        </div>
        <Link href="/dashboard/patient" className={styles.assistanceLink}>
          Back to dashboard <span aria-hidden="true">&rarr;</span>
        </Link>
      </aside>
    </PatientShell>
  );
}
