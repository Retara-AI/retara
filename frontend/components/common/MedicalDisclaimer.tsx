import Link from "next/link";
import styles from "./MedicalDisclaimer.module.css";

export interface MedicalDisclaimerProps {
  variant?: "inline" | "banner" | "print";
  showSpecialistLink?: boolean;
  className?: string;
}

export function MedicalDisclaimer({
  variant = "banner",
  showSpecialistLink = false,
  className,
}: MedicalDisclaimerProps) {
  const variantClass =
    variant === "inline"
      ? styles.inline
      : variant === "print"
        ? styles.print
        : styles.banner;

  return (
    <aside
      role="note"
      aria-label="Medical disclaimer"
      className={[styles.disclaimer, variantClass, className]
        .filter(Boolean)
        .join(" ")}
    >
      <div className={styles.header}>
        <span className={styles.badge} aria-hidden="true">
          Important notice
        </span>
        <p className={styles.title}>
          Preliminary screening only — not a medical diagnosis
        </p>
      </div>
      <p className={styles.body}>
        Retara provides AI-assisted preliminary screening and informational
        summaries only. It does not provide a medical diagnosis, prescription, or
        treatment dose. Always consult a licensed healthcare professional, such
        as an ophthalmologist or qualified clinician, for clinical evaluation and
        diagnosis.
      </p>
      {showSpecialistLink && (
        <Link href="/dashboard/patient/doctors" className={styles.link}>
          Find a licensed eye specialist →
        </Link>
      )}
    </aside>
  );
}
