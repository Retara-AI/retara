import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { LANDING_URL } from "@/lib/links";
import { RetaraLogo } from "./RetaraLogo";
import { AuthShowcaseFloat } from "./AuthShowcaseFloat";
import styles from "./AuthShell.module.css";

interface AuthShellProps {
  children: ReactNode;
}

export function AuthShell({ children }: AuthShellProps) {
  return (
    <div className={styles.page}>
      <header className={styles.mobileTopBar}>
        <RetaraLogo variant="auth" href={LANDING_URL} />
        <div className={styles.helpLinkGroup}>
          <span>Need help?</span>
          <a href="mailto:support@retara.health" className={styles.helpLink}>
            Contact support
          </a>
        </div>
      </header>

      <aside className={styles.showcasePane} aria-label="Retara platform overview">
        <div className={styles.desktopLogo}>
          <RetaraLogo variant="auth" href={LANDING_URL} />
        </div>

        <div className={styles.showcaseBody}>
          <p className={styles.eyebrow}>A clearer picture of your health</p>
          <h2 className={styles.heroTitle}>
            Better sight.
            <br />
            Better possibilities.
          </h2>
          <p className={styles.heroSubtitle}>
            AI-powered eye screening. Expert-led care.
            <br />
            All connected in one secure place.
          </p>

          <AuthShowcaseFloat className={styles.stageWrap}>
            <div className={`${styles.badgeCard} ${styles.badgeTopRight}`}>
              <p className={styles.badgeTitleSuccess}>
                <svg
                  width="14"
                  height="14"
                  viewBox="0 0 16 16"
                  fill="none"
                  aria-hidden="true"
                >
                  <path
                    d="M3.5 8.5L6.5 11.5L12.5 4.5"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
                <span>Clinical-quality imaging</span>
              </p>
              <p className={styles.badgeCaption}>Intelligence that supports care</p>
            </div>

            <div className={styles.haloRing}>
              <div className={styles.innerRing}>
                <div className={styles.fundusFrame}>
                  <Image
                    src="/images/fundus-retina.webp"
                    alt="Retinal fundus screening preview"
                    width={188}
                    height={188}
                    sizes="(max-width: 639px) 164px, 188px"
                    priority
                    className={styles.fundusImg}
                  />
                </div>
              </div>
            </div>

            <div className={`${styles.badgeCard} ${styles.badgeBottomLeft}`}>
              <p className={styles.badgeTitleNeutral}>Your next step, made simple</p>
              <p className={styles.badgeCaption}>
                Screen &rarr; Understand &rarr; Get care
              </p>
            </div>
          </AuthShowcaseFloat>
        </div>

        <div className={styles.privacyFooter}>
          <p className={styles.privacyLabel}>Private by design</p>
          <p className={styles.privacyCopy}>
            Encrypted health records. You control who sees them.
          </p>
        </div>
      </aside>

      <main className={styles.formPane}>
        <div className={styles.desktopHelpRow}>
          <div className={styles.helpLinkGroup}>
            <span>Need help?</span>
            <a href="mailto:support@retara.health" className={styles.helpLink}>
              Contact support
            </a>
          </div>
        </div>

        <div className={styles.formCenter}>{children}</div>

        <footer className={styles.legalFooter}>
          <span>&copy; 2026 Retara</span>
          <span className={styles.legalDot} aria-hidden="true">
            &bull;
          </span>
          <Link href="/login#privacy" className={styles.legalLink}>
            Privacy
          </Link>
          <span className={styles.legalDot} aria-hidden="true">
            &bull;
          </span>
          <Link href="/login#terms" className={styles.legalLink}>
            Terms
          </Link>
        </footer>
      </main>
    </div>
  );
}
