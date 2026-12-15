import type { PublicClinic } from "@/lib/api/search";
import styles from "./SearchResultCards.module.css";

interface ClinicResultCardProps {
  clinic: PublicClinic;
  onViewDoctors?: (clinicName: string) => void;
}

export function ClinicResultCard({ clinic, onViewDoctors }: ClinicResultCardProps) {
  const visibleSpecialties = clinic.specialties.slice(0, 3);
  const extraCount = Math.max(0, clinic.specialties.length - visibleSpecialties.length);

  return (
    <article className={styles.resultCard} data-testid={`clinic-card-${clinic.id}`}>
      <div className={styles.cardIdentity}>
        <div className={styles.avatarCircle} aria-hidden="true">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
            <path
              d="M4 20V6.5C4 5.7 4.7 5 5.5 5H18.5C19.3 5 20 5.7 20 6.5V20"
              stroke="currentColor"
              strokeWidth="1.75"
              strokeLinecap="round"
            />
            <path d="M2.5 20H21.5" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
            <path d="M12 8.5V13.5M9.5 11H14.5" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
          </svg>
        </div>
        <div className={styles.identityText}>
          <h3 className={styles.cardTitle}>{clinic.name || `Clinic #${clinic.id}`}</h3>
          <p className={styles.cardAccentSub}>{clinic.city || "City not listed"}</p>
        </div>
      </div>

      <div className={styles.metaGroup}>
        {clinic.address && (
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
            <span>{clinic.address}</span>
          </p>
        )}

        {(clinic.phone || clinic.contact_email) && (
          <p className={styles.metaMuted}>
            {[clinic.phone, clinic.contact_email].filter(Boolean).join(" · ")}
          </p>
        )}

        {clinic.description && (
          <p className={styles.descriptionClamp}>{clinic.description}</p>
        )}
      </div>

      <hr className={styles.divider} />

      <div className={styles.statusBlock}>
        <span className={styles.statusLabel}>Active specialists</span>
        <span className={clinic.doctor_count > 0 ? styles.statusLive : styles.statusMuted}>
          {clinic.doctor_count}{" "}
          {clinic.doctor_count === 1 ? "active specialist" : "active specialists"}
        </span>
      </div>

      {visibleSpecialties.length > 0 && (
        <div className={styles.specialtyTags} aria-label="Clinic specialties">
          {visibleSpecialties.map((specialty) => (
            <span key={specialty} className={styles.specialtyTag}>
              {specialty}
            </span>
          ))}
          {extraCount > 0 && (
            <span className={styles.specialtyTagMore}>+{extraCount} more</span>
          )}
        </div>
      )}

      <div className={styles.cardFooter}>
        <button
          type="button"
          onClick={() => onViewDoctors?.(clinic.name)}
          className={styles.primaryActionBtn}
        >
          <span>View clinic doctors</span>
          <span aria-hidden="true">&rarr;</span>
        </button>
      </div>
    </article>
  );
}
