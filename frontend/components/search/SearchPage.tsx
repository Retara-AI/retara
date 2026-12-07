"use client";

import { useEffect, useState, type FormEvent } from "react";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";
import { AuthField } from "@/components/auth/AuthField";
import { WorkspaceShell } from "@/components/workspace/WorkspaceShell";
import { useSession } from "@/lib/useSession";
import {
  searchClinics,
  searchDoctors,
  type ClinicResult,
  type DoctorResult,
  type Paginated,
} from "@/lib/api/directory";
import styles from "./SearchPage.module.css";

type SearchTab = "doctors" | "clinics";

interface AppliedFilters {
  q: string;
  city: string;
  specialty: string;
}

const DISCLAIMER =
  "Preliminary screening only. Retara never provides a medical diagnosis, " +
  "prescription, or dose. Always consult a qualified eye-care specialist.";

export function SearchPage() {
  const prefersReducedMotion = useReducedMotion();
  const { user, loading, loggingOut, logout } = useSession();

  const [tab, setTab] = useState<SearchTab>("doctors");
  const [name, setName] = useState("");
  const [city, setCity] = useState("");
  const [specialty, setSpecialty] = useState("");
  const [applied, setApplied] = useState<AppliedFilters>({
    q: "",
    city: "",
    specialty: "",
  });
  const [page, setPage] = useState(1);

  const [results, setResults] = useState<Paginated<
    DoctorResult | ClinicResult
  > | null>(null);
  const [fetching, setFetching] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function runSearch() {
      const result =
        tab === "doctors"
          ? await searchDoctors({
              q: applied.q,
              city: applied.city,
              specialty: applied.specialty,
              page,
            })
          : await searchClinics({ q: applied.q, city: applied.city, page });

      if (!active) return;
      if (result.ok) {
        setResults(result.data);
        setFetchError(null);
      } else {
        setFetchError(result.error.message);
      }
      setFetching(false);
    }

    void runSearch();

    return () => {
      active = false;
    };
  }, [tab, applied, page, refreshKey]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFetching(true);
    setFetchError(null);
    setApplied({
      q: name.trim(),
      city: city.trim(),
      specialty: tab === "doctors" ? specialty.trim() : "",
    });
    setPage(1);
  }

  function handleTabChange(nextTab: SearchTab) {
    if (nextTab === tab) return;
    setFetching(true);
    setFetchError(null);
    setTab(nextTab);
    setPage(1);
    if (nextTab === "clinics") {
      setSpecialty("");
      setApplied((previous) => ({ ...previous, specialty: "" }));
    }
  }

  function goToPage(nextPage: number) {
    setFetching(true);
    setFetchError(null);
    setPage(nextPage);
  }

  function handleRetry() {
    setFetching(true);
    setFetchError(null);
    setRefreshKey((key) => key + 1);
  }

  const total = results?.count ?? 0;
  const items = results?.results ?? [];
  const hasPrevious = Boolean(results?.previous);
  const hasNext = Boolean(results?.next);

  return (
    <LazyMotion features={domAnimation} strict>
      <WorkspaceShell
        breadcrumb="Search"
        user={user}
        loading={loading}
        onLogout={() => void logout()}
        loggingOut={loggingOut}
      >
        <m.section
          initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 8 }}
          animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
          transition={{ duration: 0.24, ease: "easeOut" }}
          className={styles.card}
          aria-live="polite"
        >
          <p className={styles.eyebrow}>Doctor discovery</p>
          <h1 className={styles.title}>Find eye care near you</h1>
          <p className={styles.copy}>
            Search active doctors and clinics by name, city, and specialty.
          </p>

          <div className={styles.tabs} role="tablist" aria-label="Search type">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "doctors"}
              className={[
                styles.tab,
                tab === "doctors" ? styles.tabActive : "",
              ]
                .filter(Boolean)
                .join(" ")}
              onClick={() => handleTabChange("doctors")}
            >
              Doctors
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "clinics"}
              className={[
                styles.tab,
                tab === "clinics" ? styles.tabActive : "",
              ]
                .filter(Boolean)
                .join(" ")}
              onClick={() => handleTabChange("clinics")}
            >
              Clinics
            </button>
          </div>

          <form className={styles.searchForm} onSubmit={handleSubmit}>
            <div className={styles.fieldRow}>
              <div className={styles.field}>
                <AuthField
                  id="search-name"
                  name="q"
                  label="Name"
                  value={name}
                  onChange={setName}
                  placeholder={
                    tab === "doctors" ? "Doctor name" : "Clinic name"
                  }
                  autoComplete="off"
                />
              </div>
              <div className={styles.field}>
                <AuthField
                  id="search-city"
                  name="city"
                  label="City"
                  value={city}
                  onChange={setCity}
                  placeholder="e.g. Lahore"
                  autoComplete="address-level2"
                />
              </div>
              {tab === "doctors" && (
                <div className={styles.field}>
                  <AuthField
                    id="search-specialty"
                    name="specialty"
                    label="Specialty"
                    value={specialty}
                    onChange={setSpecialty}
                    placeholder="e.g. Retina Specialist"
                    autoComplete="off"
                  />
                </div>
              )}
            </div>

            <button type="submit" className={styles.searchBtn}>
              Search
            </button>
          </form>

          {fetchError ? (
            <div role="alert" className={styles.errorBox}>
              <span>{fetchError}</span>
              <button
                type="button"
                className={styles.retryBtn}
                onClick={handleRetry}
              >
                Try again
              </button>
            </div>
          ) : (
            <>
              <p className={styles.resultCount} aria-live="polite">
                {fetching
                  ? "Searching..."
                  : `${total} ${tab === "doctors" ? (total === 1 ? "doctor" : "doctors") : total === 1 ? "clinic" : "clinics"} found`}
              </p>

              {fetching ? (
                <ul className={styles.resultGrid} aria-busy="true">
                  {Array.from({ length: 3 }).map((_, index) => (
                    <li
                      key={`skeleton-${index}`}
                      className={`${styles.resultCard} ${styles.skeletonCard}`}
                      aria-hidden="true"
                    />
                  ))}
                </ul>
              ) : items.length === 0 ? (
                <div className={styles.emptyState}>
                  <p className={styles.emptyTitle}>No results yet</p>
                  <p className={styles.emptyCopy}>
                    {tab === "doctors"
                      ? "No doctors matched your search. Try a different name, city, or specialty."
                      : "No clinics matched your search. Try a different name or city."}
                  </p>
                </div>
              ) : (
                <ul className={styles.resultGrid}>
                  {items.map((item) =>
                    "full_name" in item ? (
                      <li key={`doctor-${item.id}`} className={styles.resultCard}>
                        <p className={styles.cardEyebrow}>Doctor</p>
                        <h2 className={styles.cardTitle}>{item.full_name}</h2>
                        <p className={styles.cardSpecialty}>{item.specialty}</p>
                        <dl className={styles.cardMeta}>
                          <div>
                            <dt>Clinic</dt>
                            <dd>{item.clinic_name}</dd>
                          </div>
                          <div>
                            <dt>City</dt>
                            <dd>{item.city}</dd>
                          </div>
                        </dl>
                      </li>
                    ) : (
                      <li key={`clinic-${item.id}`} className={styles.resultCard}>
                        <p className={styles.cardEyebrow}>Clinic</p>
                        <h2 className={styles.cardTitle}>{item.name}</h2>
                        <dl className={styles.cardMeta}>
                          <div>
                            <dt>City</dt>
                            <dd>{item.city}</dd>
                          </div>
                        </dl>
                      </li>
                    )
                  )}
                </ul>
              )}

              {!fetching && total > 0 && (
                <nav className={styles.pagination} aria-label="Search results pages">
                  <button
                    type="button"
                    className={styles.pageBtn}
                    onClick={() => goToPage(Math.max(1, page - 1))}
                    disabled={!hasPrevious}
                  >
                    Previous
                  </button>
                  <span className={styles.pageLabel}>Page {page}</span>
                  <button
                    type="button"
                    className={styles.pageBtn}
                    onClick={() => goToPage(page + 1)}
                    disabled={!hasNext}
                  >
                    Next
                  </button>
                </nav>
              )}
            </>
          )}

          <p className={styles.disclaimer}>{DISCLAIMER}</p>
        </m.section>
      </WorkspaceShell>
    </LazyMotion>
  );
}
