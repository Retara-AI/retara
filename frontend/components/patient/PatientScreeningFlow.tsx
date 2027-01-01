"use client";

import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LazyMotion, MotionConfig, domAnimation, m } from "motion/react";
import {
  getAnalysisConsent,
  grantAnalysisConsent,
  uploadScreeningImage,
  validateScreeningImage,
  type ScreeningValidationResponse,
} from "@/lib/api/screening";
import { PatientShell } from "@/components/patient/PatientShell";
import { MedicalDisclaimer } from "@/components/common/MedicalDisclaimer";
import styles from "./PatientScreeningFlow.module.css";

type FlowStep = "consent" | "capture" | "processing" | "result";
type ModalityIntent = "fundus" | "front_eye";
type EyeSideOption = "left" | "right" | "unknown";

// IMG-01 (S2-17): the upload API accepts JPEG/PNG only, up to 10 MB.
const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_TYPES = new Set(["image/jpeg", "image/png"]);

const PROCESSING_STAGES = [
  "Sending your photo securely",
  "Checking eye photo type",
  "Checking clarity and lighting",
  "Preparing your result",
] as const;

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatModalityName(modality: string): string {
  if (modality === "fundus") return "Retinal (fundus)";
  if (modality === "front_eye") return "Front-eye";
  return "Not an eye photo";
}

export function PatientScreeningFlow() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);

  const [step, setStep] = useState<FlowStep>("consent");
  const [consentChecked, setConsentChecked] = useState(false);
  const [submittingConsent, setSubmittingConsent] = useState(false);
  const [consentError, setConsentError] = useState<string | null>(null);

  const [modalityIntent, setModalityIntent] = useState<ModalityIntent>("fundus");
  const [eyeSide, setEyeSide] = useState<EyeSideOption>("left");
  const [source, setSource] = useState<"upload" | "camera">("upload");

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [uploadPercent, setUploadPercent] = useState<number | null>(null);
  const [activeStage, setActiveStage] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<ScreeningValidationResponse | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  // CON-01 / S2-13: skip the consent dialog when consent for the current
  // version is already recorded; a consent-version bump re-shows it.
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const res = await getAnalysisConsent();
      if (!cancelled && res.ok && res.data.granted) {
        setStep("capture");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!submitting || uploadPercent !== null) {
      return;
    }
    const timer = window.setInterval(() => {
      setActiveStage((prev) =>
        prev < PROCESSING_STAGES.length - 1 ? prev + 1 : prev
      );
    }, 650);
    return () => window.clearInterval(timer);
  }, [submitting, uploadPercent]);

  function handleSelectFile(file: File | null, captureSource: "upload" | "camera") {
    setErrorMessage(null);
    if (!file) return;

    if (file.type && !ALLOWED_TYPES.has(file.type.toLowerCase())) {
      setErrorMessage("Unsupported file type. Please choose a JPG or PNG image.");
      return;
    }
    if (file.size <= 0) {
      setErrorMessage("The selected file is empty.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setErrorMessage("File exceeds the 10 MB maximum size.");
      return;
    }

    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    const nextUrl = URL.createObjectURL(file);
    setSelectedFile(file);
    setPreviewUrl(nextUrl);
    setSource(captureSource);
    setResult(null);
    setErrorMessage(null);
  }

  function handleInputChange(
    e: ChangeEvent<HTMLInputElement>,
    captureSource: "upload" | "camera"
  ) {
    const file = e.target.files?.[0] ?? null;
    handleSelectFile(file, captureSource);
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0] ?? null;
    handleSelectFile(file, "upload");
  }

  async function handleAcceptConsent() {
    if (submittingConsent || !consentChecked) return;
    setSubmittingConsent(true);
    setConsentError(null);

    const res = await grantAnalysisConsent();
    setSubmittingConsent(false);

    if (!res.ok) {
      setConsentError(res.message);
      return;
    }
    setConsentChecked(false);
    setStep("capture");
  }

  async function handleSubmitValidation() {
    if (!selectedFile || submitting) return;
    setSubmitting(true);
    setActiveStage(0);
    setErrorMessage(null);
    setResult(null);
    setUploadPercent(0);
    setStep("processing");

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("eye_side", eyeSide);
    formData.append("source", source);
    // IMG-02 / S2-21: record the image type the patient selected.
    formData.append("image_type", modalityIntent);

    // IMG-01 / S2-18: store the image first, reporting real upload progress.
    const uploadRes = await uploadScreeningImage(formData, setUploadPercent);
    if (!uploadRes.ok) {
      setSubmitting(false);
      setUploadPercent(null);
      setErrorMessage(uploadRes.message);
      // The backend consent gate rejected the upload (version bump or
      // revoked consent): return to the consent dialog for re-acceptance.
      if (uploadRes.code === "consent_required") {
        setConsentChecked(false);
        setStep("consent");
        return;
      }
      setStep("capture");
      return;
    }

    const res = await validateScreeningImage(formData);
    setSubmitting(false);
    setUploadPercent(null);

    if (!res.ok) {
      setErrorMessage(res.message);
      // The backend consent gate rejected the analysis (version bump or
      // revoked consent): return to the consent dialog so it can be re-accepted.
      if (res.code === "consent_required") {
        setConsentChecked(false);
        setStep("consent");
        return;
      }
      setStep("capture");
      return;
    }

    setResult(res.data);
    setStep("result");
  }

  function handleResetForNewUpload() {
    setResult(null);
    setErrorMessage(null);
    setStep("capture");
  }

  const currentStepIndex =
    step === "consent" ? 1 : step === "capture" ? 2 : 3;

  const qualityBadgeClass =
    result?.quality_status === "GOOD"
      ? styles.badgeSuccess
      : result?.quality_status === "USABLE"
        ? styles.badgeWarning
        : styles.badgeRejected;

  const qualityBadgeText = !result?.accepted
    ? "Photo not accepted"
    : result.quality_status === "GOOD"
      ? "Clear photo"
      : result.quality_status === "USABLE"
        ? "Usable with notice"
        : "Needs retake";

  return (
    <PatientShell breadcrumb="Screening">
      <LazyMotion features={domAnimation}>
        <MotionConfig reducedMotion="user">
          <div className={styles.page}>
            <div>
              <p className={styles.eyebrow}>EYE SCREENING</p>
              <h1 className={styles.title}>
                {step === "result"
                  ? "Photo check complete"
                  : step === "processing"
                    ? "Checking your eye photo"
                    : "Let’s take a closer look"}
              </h1>
              <p className={styles.subtitle}>
                {step === "result"
                  ? "Here is what we found from your uploaded eye photo."
                  : step === "processing"
                    ? "Checking photo type, clarity, and lighting."
                    : "A few simple steps to check your eye photo."}
              </p>
            </div>

            <nav className={styles.stepperCard} aria-label="Screening steps">
              <div className={`${styles.stepItem} ${currentStepIndex > 1 ? styles.stepItemDone : styles.stepItemActive}`}>
                <span className={`${styles.stepDot} ${currentStepIndex > 1 ? styles.stepDotDone : styles.stepDotActive}`}>
                  {currentStepIndex > 1 ? "✓" : "1"}
                </span>
                <span>Consent</span>
              </div>
              <span className={styles.stepDivider} aria-hidden="true" />
              <div className={`${styles.stepItem} ${currentStepIndex === 2 ? styles.stepItemActive : currentStepIndex > 2 ? styles.stepItemDone : ""}`}>
                <span className={`${styles.stepDot} ${currentStepIndex === 2 ? styles.stepDotActive : currentStepIndex > 2 ? styles.stepDotDone : ""}`}>
                  {currentStepIndex > 2 ? "✓" : "2"}
                </span>
                <span>Capture</span>
              </div>
              <span className={styles.stepDivider} aria-hidden="true" />
              <div className={`${styles.stepItem} ${currentStepIndex === 3 ? styles.stepItemActive : ""}`}>
                <span className={`${styles.stepDot} ${currentStepIndex === 3 ? styles.stepDotActive : ""}`}>
                  3
                </span>
                <span>Photo check</span>
              </div>
              <span className={styles.stepDivider} aria-hidden="true" />
              <div className={styles.stepItem}>
                <span className={styles.stepDot}>4</span>
                <span>AI analysis (pending)</span>
              </div>
              <span className={styles.stepDivider} aria-hidden="true" />
              <div className={styles.stepItem}>
                <span className={styles.stepDot}>5</span>
                <span>Report (pending)</span>
              </div>
            </nav>

            {errorMessage && (
              <div className={styles.errorAlert} role="alert">
                {errorMessage}
              </div>
            )}

            {step === "processing" ? (
              <m.section
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.22 }}
                className={styles.processingCard}
                aria-busy="true"
                aria-label="Image validation in progress"
              >
                <div className={styles.scanPreviewBox}>
                  {previewUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={previewUrl}
                      alt="Eye image being inspected"
                      className={styles.scanPreviewImg}
                    />
                  ) : null}
                  <div className={styles.scanLine} aria-hidden="true" />
                </div>
                <div>
                  <h2 className={styles.cardTitle}>Checking your photo</h2>
                  <p className={styles.cardSub}>
                    Making sure your eye photo is clear, well-lit, and ready for screening.
                  </p>
                  {uploadPercent !== null ? (
                    /* IMG-01 / S2-18: real upload progress while the image
                       is being stored. */
                    <div
                      className={styles.uploadProgress}
                      role="status"
                      aria-live="polite"
                      aria-label="Upload progress"
                    >
                      <div className={styles.uploadProgressTrack}>
                        <div
                          className={styles.uploadProgressFill}
                          style={{ width: `${uploadPercent}%` }}
                        />
                      </div>
                      <p className={styles.cardSub}>
                        Sending your photo securely… {uploadPercent}%
                      </p>
                    </div>
                  ) : (
                    <ul className={styles.stageList}>
                      {PROCESSING_STAGES.map((label, idx) => {
                        const isDone = idx < activeStage;
                        const isActive = idx === activeStage;
                        return (
                          <li
                            key={label}
                            className={`${styles.stageItem} ${
                              isActive
                                ? styles.stageItemActive
                                : isDone
                                  ? styles.stageItemDone
                                  : ""
                            }`}
                          >
                            {isActive ? (
                              <span className={styles.stagePulse} aria-hidden="true" />
                            ) : (
                              <span aria-hidden="true">{isDone ? "✓" : "•"}</span>
                            )}
                            <span>{label}</span>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </div>
              </m.section>
            ) : step !== "result" ? (
              <>
                <div className={styles.captureGrid}>
                  <div className={styles.card}>
                    <div>
                      <h2 className={styles.cardTitle}>Add your eye images</h2>
                      <p className={styles.cardSub}>
                        Choose your expected scan type and upload an image for modality and quality validation.
                      </p>
                    </div>

                    <div className={styles.modalityTabs} role="tablist" aria-label="Scan type">
                      <button
                        type="button"
                        role="tab"
                        aria-selected={modalityIntent === "fundus"}
                        onClick={() => setModalityIntent("fundus")}
                        className={`${styles.modalityTab} ${modalityIntent === "fundus" ? styles.modalityTabActive : ""}`}
                      >
                        Fundus image
                      </button>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={modalityIntent === "front_eye"}
                        onClick={() => setModalityIntent("front_eye")}
                        className={`${styles.modalityTab} ${modalityIntent === "front_eye" ? styles.modalityTabActive : ""}`}
                      >
                        Front-eye photo
                      </button>
                    </div>

                    <div className={styles.uploadSplit}>
                      <div
                        className={`${styles.dropzone} ${dragActive ? styles.dropzoneActive : ""}`}
                        onDragOver={(e) => {
                          e.preventDefault();
                          setDragActive(true);
                        }}
                        onDragLeave={() => setDragActive(false)}
                        onDrop={handleDrop}
                      >
                        <input
                          ref={fileInputRef}
                          type="file"
                          accept="image/jpeg,image/png"
                          onChange={(e) => handleInputChange(e, "upload")}
                          hidden
                          aria-label="Choose eye image file"
                        />
                        {previewUrl && selectedFile ? (
                          <m.div
                            initial={{ opacity: 0, scale: 0.98 }}
                            animate={{ opacity: 1, scale: 1 }}
                            transition={{ duration: 0.2 }}
                            className={styles.previewWrap}
                          >
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={previewUrl}
                              alt="Selected eye scan preview"
                              className={styles.previewImg}
                            />
                            <p className={styles.dropSub}>
                              {selectedFile.name} · {formatBytes(selectedFile.size)}
                            </p>
                            <button
                              type="button"
                              onClick={() => fileInputRef.current?.click()}
                              className={styles.secondaryBtn}
                            >
                              Change image
                            </button>
                          </m.div>
                        ) : (
                          <>
                            <p className={styles.dropTitle}>Drop your eye image here</p>
                            <p className={styles.dropSub}>or browse from your device</p>
                            <button
                              type="button"
                              onClick={() => fileInputRef.current?.click()}
                              className={styles.primaryBtn}
                            >
                              Choose image
                            </button>
                          </>
                        )}
                      </div>

                      <div className={styles.cameraCard}>
                        <div>
                          <h3 className={styles.cameraTitle}>Live camera</h3>
                          <p className={styles.cameraCopy}>
                            Capture a front-eye photo directly using your device camera.
                          </p>
                        </div>
                        <input
                          ref={cameraInputRef}
                          type="file"
                          accept="image/jpeg,image/png"
                          capture="environment"
                          onChange={(e) => handleInputChange(e, "camera")}
                          hidden
                          aria-label="Capture eye image from camera"
                        />
                        <button
                          type="button"
                          onClick={() => cameraInputRef.current?.click()}
                          className={styles.secondaryBtn}
                        >
                          Enable camera
                        </button>
                      </div>
                    </div>

                    <p className={styles.dropSub}>
                      Supported: JPG, PNG · Up to 10 MB
                    </p>

                    <div className={styles.eyeRow} role="radiogroup" aria-label="Eye selection">
                      <span className={styles.eyeLabel}>Eye</span>
                      <button
                        type="button"
                        role="radio"
                        aria-checked={eyeSide === "left"}
                        onClick={() => setEyeSide("left")}
                        className={`${styles.eyeChoice} ${eyeSide === "left" ? styles.eyeChoiceActive : ""}`}
                      >
                        Left eye
                      </button>
                      <button
                        type="button"
                        role="radio"
                        aria-checked={eyeSide === "right"}
                        onClick={() => setEyeSide("right")}
                        className={`${styles.eyeChoice} ${eyeSide === "right" ? styles.eyeChoiceActive : ""}`}
                      >
                        Right eye
                      </button>
                      <button
                        type="button"
                        role="radio"
                        aria-checked={eyeSide === "unknown"}
                        onClick={() => setEyeSide("unknown")}
                        className={`${styles.eyeChoice} ${eyeSide === "unknown" ? styles.eyeChoiceActive : ""}`}
                      >
                        Unspecified / Both
                      </button>
                    </div>
                  </div>

                  <aside className={styles.card}>
                    <h2 className={styles.cardTitle}>A good image matters</h2>
                    <ul className={styles.tipList}>
                      <li className={styles.tipItem}>
                        <span className={styles.tipNum}>01</span>
                        <div>
                          <p className={styles.tipTitle}>Use the correct image</p>
                          <p className={styles.tipCopy}>
                            Upload a fundus scan from a retinal camera or a clear front-eye photo. Non-eye photos are automatically rejected.
                          </p>
                        </div>
                      </li>
                      <li className={styles.tipItem}>
                        <span className={styles.tipNum}>02</span>
                        <div>
                          <p className={styles.tipTitle}>Keep it clear</p>
                          <p className={styles.tipCopy}>
                            Avoid heavy blur, glare, and shadows. Keep the eye centered and in focus so the quality check passes.
                          </p>
                        </div>
                      </li>
                      <li className={styles.tipItem}>
                        <span className={styles.tipNum}>03</span>
                        <div>
                          <p className={styles.tipTitle}>Label the eye side</p>
                          <p className={styles.tipCopy}>
                            Select left or right eye accurately before uploading so your scan metadata stays organized.
                          </p>
                        </div>
                      </li>
                    </ul>
                    <p className={styles.privacyNote}>
                      Your images are validated securely on Retara servers.
                    </p>
                  </aside>
                </div>

                <div className={styles.footerBar}>
                  <Link href="/dashboard/patient" className={styles.secondaryBtn}>
                    Save &amp; exit
                  </Link>
                  <button
                    type="button"
                    disabled={!selectedFile || submitting}
                    onClick={() => void handleSubmitValidation()}
                    className={styles.primaryBtn}
                  >
                    Continue to quality check →
                  </button>
                </div>
              </>
            ) : result ? (
              <m.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.24 }}
                className={styles.page}
              >
                <div className={styles.resultGrid}>
                  <div className={styles.card}>
                    <div className={styles.resultHeader}>
                      <h2 className={styles.cardTitle}>
                        {eyeSide === "unknown"
                          ? "Eye scan"
                          : `${eyeSide === "left" ? "Left" : "Right"} eye`}{" "}
                        · {formatModalityName(result.modality)}
                      </h2>
                      <span className={qualityBadgeClass}>{qualityBadgeText}</span>
                    </div>

                    {previewUrl && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={previewUrl}
                        alt="Validated eye scan"
                        className={styles.previewImg}
                      />
                    )}

                    <p className={styles.dropSub}>
                      {selectedFile?.name} ·{" "}
                      {selectedFile ? formatBytes(selectedFile.size) : ""}
                    </p>
                  </div>

                  <div className={styles.card}>
                    <h2 className={styles.cardTitle}>Photo check summary</h2>

                    <div
                      className={
                        !result.accepted || result.quality_status === "REJECT"
                          ? styles.qualityBannerRejected
                          : result.quality_status === "USABLE"
                            ? styles.qualityBannerWarning
                            : styles.qualityBannerSuccess
                      }
                      role={!result.accepted || result.quality_status === "REJECT" ? "alert" : "status"}
                    >
                      <div>
                        <strong>
                          {!result.accepted
                            ? "Please upload an eye photo"
                            : result.quality_status === "GOOD"
                              ? "Photo looks clear"
                              : result.quality_status === "USABLE"
                                ? "Photo is usable"
                                : "Please retake your photo"}
                        </strong>
                        {!result.accepted || result.quality_status === "REJECT" ? (
                          result.quality_reasons.length > 0 ? (
                            <ul className={styles.reasonList}>
                              {result.quality_reasons.map((r) => (
                                <li key={r}>{r}</li>
                              ))}
                            </ul>
                          ) : (
                            <p style={{ marginTop: "4px" }}>{result.message}</p>
                          )
                        ) : (
                          <p style={{ marginTop: "4px" }}>
                            {result.quality_status === "USABLE"
                              ? (result.quality_warning ?? result.message)
                              : "Your image looks clear enough for the next screening step."}
                          </p>
                        )}
                      </div>
                    </div>

                    <ul className={styles.checkList}>
                      <li className={styles.checkItem}>
                        <span className={styles.checkTitle}>Photo type</span>
                        <span className={styles.checkSub}>
                          {formatModalityName(result.modality)}
                        </span>
                      </li>

                      <li className={styles.checkItem}>
                        <span className={styles.checkTitle}>Clarity and lighting</span>
                        <span className={styles.checkSub}>
                          {!result.accepted
                            ? "Could not check — please upload an eye photo."
                            : result.quality_status === "GOOD"
                              ? "Clear and well-lit"
                              : result.quality_status === "USABLE"
                                ? "Usable, with minor lighting or focus limitations"
                                : "Needs a clearer photo"}
                        </span>
                      </li>

                      <li className={styles.checkItem}>
                        <span className={styles.checkTitle}>Next step</span>
                        <span className={styles.checkSub}>
                          {result.screening_eligible
                            ? result.routing?.model_configured
                              ? "Your photo is ready for screening."
                              : "Your photo is ready, though automated disease screening is not available yet. Please consult an eye care specialist."
                            : "Please upload a clearer single photograph of your eye to continue."}
                        </span>
                      </li>
                    </ul>
                  </div>
                </div>

                <MedicalDisclaimer variant="banner" showSpecialistLink />

                <div className={styles.footerBar}>
                  <button
                    type="button"
                    onClick={handleResetForNewUpload}
                    className={styles.secondaryBtn}
                  >
                    {!result.accepted || result.quality_status === "REJECT"
                      ? "Upload a better image"
                      : "Replace image"}
                  </button>
                  <Link href="/dashboard/patient/doctors" className={styles.primaryBtn}>
                    Find a specialist →
                  </Link>
                </div>
              </m.div>
            ) : null}
          </div>
        </MotionConfig>
      </LazyMotion>

      {step === "consent" && (
        <div
          className={styles.modalOverlay}
          role="dialog"
          aria-modal="true"
          aria-labelledby="consent-modal-title"
        >
          <div className={styles.modalCard}>
            <div className={styles.modalHeader}>
              <div>
                <h2 id="consent-modal-title" className={styles.modalTitle}>
                  Before we begin
                </h2>
                <p className={styles.modalKicker}>Your health. Your choice.</p>
              </div>
              <button
                type="button"
                onClick={() => router.push("/dashboard/patient")}
                aria-label="Close consent dialog"
                className={styles.modalClose}
              >
                ×
              </button>
            </div>

            <p className={styles.cardSub}>
              Please review how Retara uses your images and what an AI-assisted screening can — and cannot — tell you.
            </p>

            <ul className={styles.tipList}>
              <li className={styles.tipItem}>
                <span className={styles.tipNum}>01</span>
                <div>
                  <p className={styles.tipTitle}>AI-assisted, not a diagnosis</p>
                  <p className={styles.tipCopy}>
                    This workflow checks image modality and technical quality. Only a qualified eye care professional can diagnose a condition.
                  </p>
                </div>
              </li>
              <li className={styles.tipItem}>
                <span className={styles.tipNum}>02</span>
                <div>
                  <p className={styles.tipTitle}>Your images stay protected</p>
                  <p className={styles.tipCopy}>
                    Images are processed securely on Retara servers and linked only to your account.
                  </p>
                </div>
              </li>
              <li className={styles.tipItem}>
                <span className={styles.tipNum}>03</span>
                <div>
                  <p className={styles.tipTitle}>Do not wait in an emergency</p>
                  <p className={styles.tipCopy}>
                    Sudden vision loss, severe eye pain, or flashes need urgent in-person medical attention.
                  </p>
                </div>
              </li>
            </ul>

            <label className={styles.consentCheck}>
              <input
                type="checkbox"
                checked={consentChecked}
                onChange={(e) => setConsentChecked(e.target.checked)}
              />
              <span>
                I understand and consent to AI-assisted screening and the processing of my eye images as described in the Privacy policy.
              </span>
            </label>

            {consentError && (
              <div className={styles.errorAlert} role="alert">
                {consentError}
              </div>
            )}

            <div className={styles.modalActions}>
              <button
                type="button"
                onClick={() => router.push("/dashboard/patient")}
                className={styles.secondaryBtn}
              >
                Not now
              </button>
              <button
                type="button"
                disabled={!consentChecked || submittingConsent}
                onClick={() => void handleAcceptConsent()}
                className={styles.primaryBtn}
              >
                {submittingConsent ? "Saving…" : "Agree & continue"}
              </button>
            </div>
          </div>
        </div>
      )}
    </PatientShell>
  );
}
