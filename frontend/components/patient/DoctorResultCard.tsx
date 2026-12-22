import Link from "next/link";
import type { PublicDoctor } from "@/lib/api/search";
import styles from "./SearchResultCards.module.css";

interface DoctorResultCardProps {
  doctor: PublicDoctor;
}

export function getInitials(fullName: string): string {
  const cleaned = fullName
    .replace(/^dr\.?\s+/i, "")
    .trim();
  const parts = cleaned.split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "DR";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

function formatSlotPreview(slotStart: string): string {
  const parsed = new Date(slotStart);
  if (Number.isNaN(parsed.getTime())) {
    return slotStart;
  }
  const datePart = parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
  const timePart = parsed.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
  return `${datePart}, ${timePart}`;
}

export function DoctorResultCard({ doctor }: DoctorResultCardProps) {
  const initials = getInitials(doctor.full_name);
  const clinicAndCity = [doctor.clinic_name, doctor.city].filter(Boolean).join(" · ");
  const hasFee = doctor.consultation_fee !== null && doctor.consultation_fee !== "";
  const hasExperience = doctor.experience_years !== null;
  const nextSlot = doctor.availability[0];

  return (
    <article className={styles.resultCard} data-testid={`doctor-card-${doctor.id}`}>
      <div className={styles.cardIdentity}>
        <div className={styles.avatarCircle} aria-hidden="true">
          {initials}
        </div>
        <div className={styles.identityText}>
          <h3 className={styles.cardTitle}>{doctor.full_name || "Specialist"}</h3>
          <p className={styles.cardAccentSub}>
            {doctor.specialty || "Ophthalmology"}
          </p>
        </div>
      </div>

      <div className={styles.metaGroup}>
        {(hasExperience || hasFee) && (
          <p className={styles.metaMuted}>
            {[
              hasExperience ? `${doctor.experience_years} years experience` : null,
              hasFee ? `Fee: ${doctor.consultation_fee}` : null,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        )}

        <p className={styles.metaLine}>
          <svg
            width="14"
            height="14"
            viewBox="0 0 16 16"
            fill="none"
            aria-hidden="true"
            style={{ flexShrink: 0, marginTop: 2, color: "var(--ink-placeholder)" }}
          >
            <path
              d="M8 1.8C5.4 1.8 3.3 3.9 3.3 6.5C3.3 9.9 8 14.2 8 14.2C8 14.2 12.7 9.9 12.7 6.5C12.7 3.9 10.6 1.8 8 1.8Z"
              stroke="currentColor"
              strokeWidth="1.35"
            />
            <circle cx="8" cy="6.5" r="1.6" stroke="currentColor" strokeWidth="1.35" />
          </svg>
          <span>{clinicAndCity || "Clinic details unavailable"}</span>
        </p>

        {doctor.bio && <p className={styles.descriptionClamp}>{doctor.bio}</p>}
      </div>

      <hr className={styles.divider} />

      <div className={styles.statusBlock}>
        <span className={styles.statusLabel}>Availability</span>
        {nextSlot ? (
          <span className={styles.statusLive}>
            {formatSlotPreview(nextSlot.slot_start)}
            {doctor.availability.length > 1
              ? ` (+${doctor.availability.length - 1} more)`
              : ""}
          </span>
        ) : (
          <span className={styles.statusMuted}>No slots published yet</span>
        )}
      </div>

      <div className={styles.cardFooter}>
        <Link
          href={`/dashboard/patient/doctors/${doctor.id}`}
          aria-label={`View profile for ${doctor.full_name || "specialist"}`}
          className={styles.primaryActionBtn}
        >
          View profile <span aria-hidden="true">→</span>
        </Link>
      </div>
    </article>
  );
}
