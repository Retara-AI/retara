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
import {
  validateScreeningImage,
  type ScreeningValidationResponse,
} from "@/lib/api/screening";
import { PatientShell } from "@/components/patient/PatientShell";
import { MedicalDisclaimer } from "@/components/common/MedicalDisclaimer";
import styles from "./PatientScreeningFlow.module.css";

type FlowStep = "consent" | "capture" | "result";
type ModalityIntent = "fundus" | "front_eye";
type EyeSideOption = "left" | "right" | "unknown";

const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatModalityName(modality: string): string {
  if (modality === "fundus") return "Fundus";
  if (modality === "front_eye") return "Front-eye";
  return "Rejected";
}

function formatRoutingDestination(dest: string | undefined): string {
  if (dest === "model_a") return "Model A (Fundus screening — pending integration)";
  if (dest === "model_b") return "Model B (Front-eye screening — pending integration)";
  return "None (Blocked from disease models)";
}

export function PatientScreeningFlow() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);

  const [step, setStep] = useState<FlowStep>("consent");
  const [consentChecked, setConsentChecked] = useState(false);

  const [modalityIntent, setModalityIntent] = useState<ModalityIntent>("fundus");
  const [eyeSide, setEyeSide] = useState<EyeSideOption>("left");
  const [source, setSource] = useState<"upload" | "camera">("upload");

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<ScreeningValidationResponse | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  function handleSelectFile(file: File | null, captureSource: "upload" | "camera") {
    setErrorMessage(null);
    if (!file) return;

    if (file.type && !ALLOWED_TYPES.has(file.type.toLowerCase())) {
      setErrorMessage("Unsupported file type. Please choose a JPG, PNG, or WEBP image.");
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

  async function handleSubmitValidation() {
    if (!selectedFile || submitting) return;
    setSubmitting(true);
    setErrorMessage(null);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("eye_side", eyeSide);
    formData.append("source", source);

    const res = await validateScreeningImage(formData);
    setSubmitting(false);

    if (!res.ok) {
      setErrorMessage(res.message);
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

  const currentStepIndex = step === "consent" ? 1 : step === "capture" ? 2 : 3;

  return (
    <PatientShell breadcrumb="Screening">
      <div className={styles.page}>
        <div>
          <p className={styles.eyebrow}>EYE SCREENING</p>
          <h1 className={styles.title}>
            {step === "result" ? "Quality comes first" : "Let’s take a closer look"}
          </h1>
          <p className={styles.subtitle}>
            {step === "result"
              ? "We validate image modality before running any downstream screening."
              : "A few simple steps to validate your eye scan."}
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
            <span>Modality check</span>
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

        {step !== "result" ? (
          <>
            <div className={styles.captureGrid}>
              <div className={styles.card}>
                <div>
                  <h2 className={styles.cardTitle}>Add your eye images</h2>
                  <p className={styles.cardSub}>
                    Choose your expected scan type and upload an image for modality validation.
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
                      accept="image/jpeg,image/png,image/webp"
                      onChange={(e) => handleInputChange(e, "upload")}
                      hidden
                      aria-label="Choose eye image file"
                    />
                    {previewUrl && selectedFile ? (
                      <div className={styles.previewWrap}>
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
                      </div>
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
                      accept="image/jpeg,image/png,image/webp"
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
                  Supported: JPG, PNG, WEBP · Up to 10 MB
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
                        Avoid heavy blur, glare, and shadows. Keep the eye centered and in focus.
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
                {submitting ? "Validating modality..." : "Continue to quality check →"}
              </button>
            </div>
          </>
        ) : result ? (
          <>
            <div className={styles.resultGrid}>
              <div className={styles.card}>
                <div className={styles.resultHeader}>
                  <h2 className={styles.cardTitle}>
                    {eyeSide === "unknown" ? "Eye scan" : `${eyeSide === "left" ? "Left" : "Right"} eye`} ·{" "}
                    {formatModalityName(result.modality)}
                  </h2>
                  <span
                    className={
                      result.accepted ? styles.badgeSuccess : styles.badgeRejected
                    }
                  >
                    {result.accepted ? "Modality accepted" : "Image rejected"}
                  </span>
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
                  {selectedFile?.name} · {selectedFile ? formatBytes(selectedFile.size) : ""} · Scan #
                  {result.scan_id ?? "—"}
                </p>

                <div className={styles.probGrid}>
                  <div className={styles.probItem}>
                    <span>Fundus</span>
                    <strong>{(result.probabilities.fundus * 100).toFixed(2)}%</strong>
                  </div>
                  <div className={styles.probItem}>
                    <span>Front-eye</span>
                    <strong>{(result.probabilities.front_eye * 100).toFixed(2)}%</strong>
                  </div>
                  <div className={styles.probItem}>
                    <span>Face / selfie</span>
                    <strong>{(result.probabilities.face_or_selfie * 100).toFixed(2)}%</strong>
                  </div>
                  <div className={styles.probItem}>
                    <span>Non-eye / other</span>
                    <strong>
                      {((result.probabilities.non_eye + result.probabilities.other_medical) * 100).toFixed(2)}%
                    </strong>
                  </div>
                </div>
              </div>

              <div className={styles.card}>
                <h2 className={styles.cardTitle}>Validation &amp; routing checks</h2>
                <ul className={styles.checkList}>
                  <li className={styles.checkItem}>
                    <span className={styles.checkTitle}>
                      {result.accepted
                        ? `${formatModalityName(result.modality)} modality detected`
                        : "Non-eye or low-confidence image rejected"}
                    </span>
                    <span className={styles.checkSub}>
                      Eye score: {(result.eye_score * 100).toFixed(2)}% (threshold:{" "}
                      {(result.threshold * 100).toFixed(2)}%)
                    </span>
                  </li>

                  <li className={styles.checkItem}>
                    <span className={styles.checkTitle}>Image quality validator</span>
                    <span className={styles.checkSub}>
                      Status: {result.quality_check} · Screening eligible:{" "}
                      {result.screening_eligible ? "Yes" : "No (pending quality check)"}
                    </span>
                  </li>

                  <li className={styles.checkItem}>
                    <span className={styles.checkTitle}>SCR-04 model routing</span>
                    <span className={styles.checkSub}>
                      Destination: {formatRoutingDestination(result.routing?.selected_destination)}
                    </span>
                    <span className={styles.checkSub}>
                      Routing status: {result.routing?.routing_status ?? "not_routed"} —{" "}
                      {result.routing?.reason ?? result.message}
                    </span>
                  </li>
                </ul>

                <div className={styles.pendingNotice} role="status">
                  {result.accepted
                    ? "Dedicated image-quality validation and disease-analysis models (Model A / Model B) are pending integration."
                    : result.message}
                </div>
              </div>
            </div>

            <MedicalDisclaimer variant="banner" showSpecialistLink />

            <div className={styles.footerBar}>
              <button
                type="button"
                onClick={handleResetForNewUpload}
                className={styles.secondaryBtn}
              >
                Replace image
              </button>
              <Link href="/dashboard/patient/doctors" className={styles.primaryBtn}>
                Find a specialist →
              </Link>
            </div>
          </>
        ) : null}
      </div>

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
                    This workflow checks image modality and prepares your scan. Only a qualified eye care professional can diagnose a condition.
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
                disabled={!consentChecked}
                onClick={() => setStep("capture")}
                className={styles.primaryBtn}
              >
                Agree &amp; continue
              </button>
            </div>
          </div>
        </div>
      )}
    </PatientShell>
  );
}
