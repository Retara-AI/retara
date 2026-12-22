"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getDoctorDetail, type PublicDoctor } from "@/lib/api/search";
import { getInitials } from "./DoctorResultCard";
import { PatientShell } from "./PatientShell";
import { formatWindow } from "./schedule";
import cards from "./SearchResultCards.module.css";
import directory from "./PatientDirectorySearch.module.css";
import styles from "./DoctorDetail.module.css";

function Profile({ doctor }: { doctor: PublicDoctor }) {
  const years = doctor.experience_years;
  return (
    <article className={styles.profile}>
      <div className={cards.resultCard}>
        <header className={styles.identity}>
          <span aria-hidden="true" className={cards.avatarCircle}>{getInitials(doctor.full_name)}</span>
          <div>
            <h1 className={directory.pageTitle}>{doctor.full_name || "Specialist"}</h1>
            <p className={cards.cardAccentSub}>{doctor.specialty || "Specialty not listed"}</p>
          </div>
        </header>
        <dl className={styles.facts}>
          <div><dt>Clinic</dt><dd>{doctor.clinic_name || "Not listed"}</dd></div>
          <div><dt>Location</dt><dd>{doctor.city || "Not listed"}</dd></div>
          <div><dt>Consultation fee</dt><dd>{doctor.consultation_fee || "Not listed"}</dd></div>
          <div>
            <dt>Experience</dt>
            <dd>{years === null ? "Not listed" : `${years} ${years === 1 ? "year" : "years"}`}</dd>
          </div>
        </dl>
        {doctor.bio.trim() && (
          <section>
            <h2>About the doctor</h2>
            <p className={styles.bio}>{doctor.bio}</p>
          </section>
        )}
      </div>
      <section className={cards.resultCard} aria-labelledby="schedule">
        <h2 id="schedule">Upcoming scheduled availability</h2>
        {doctor.availability.length ? (
          <>
            <p>Times are shown in your local time zone ({Intl.DateTimeFormat().resolvedOptions().timeZone}).
              Scheduled hours do not guarantee an appointment. Confirm timing with the clinic.</p>
            <ul className={styles.windows}>
              {doctor.availability.map(({ id, slot_start, slot_end }) => (
                <li key={id}>{formatWindow(slot_start, slot_end)}</li>
              ))}
            </ul>
          </>
        ) : (
          <p>No upcoming availability is scheduled. Contact the clinic for current hours.</p>
        )}
      </section>
    </article>
  );
}

type Result = PublicDoctor | "loading" | "missing" | "error";

function ProfileRequest({ doctorId }: { doctorId: string }) {
  const [result, setResult] = useState<Result>("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    getDoctorDetail(doctorId, signal).then(
      (doctor) => { if (!signal.aborted) setResult(doctor ?? "missing"); },
      () => { if (!signal.aborted) setResult("error"); },
    );
    return () => controller.abort();
  }, [doctorId, attempt]);

  if (result === "loading") return <p role="status">Loading doctor profile…</p>;
  if (result === "missing") {
    return (
      <div role="status" className={cards.resultCard}>
        <h1 className={directory.pageTitle}>Doctor not found</h1>
        <p>This profile is unavailable. Return to search to find another specialist.</p>
      </div>
    );
  }
  if (result === "error") {
    return (
      <div className={cards.resultCard}>
        <p role="alert">We couldn’t load this doctor’s profile. Please try again.</p>
        <div className={styles.retry}>
          <button type="button" className={cards.primaryActionBtn} onClick={() => {
            setResult("loading");
            setAttempt((value) => value + 1);
          }}>Try again</button>
        </div>
      </div>
    );
  }
  return <Profile doctor={result} />;
}

export function DoctorDetail({ doctorId }: { doctorId: string }) {
  return (
    <PatientShell breadcrumb="Doctors / Doctor profile">
      <Link className={styles.back} href="/dashboard/patient/doctors">
        <span aria-hidden="true">←</span> Back to doctor search
      </Link>
      <ProfileRequest doctorId={doctorId} />
      <p className={directory.pageSubtitle}>Consult a qualified eye-care professional for medical advice.</p>
    </PatientShell>
  );
}
