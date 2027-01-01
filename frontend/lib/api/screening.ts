import { apiFetch, ensureCsrfCookie } from "@/lib/api/auth";

export interface ModalityProbabilities {
  fundus: number;
  front_eye: number;
  face_or_selfie: number;
  non_eye: number;
  other_medical: number;
}

export interface ScreeningRoutingResult {
  request_id: string;
  modality: "fundus" | "front_eye" | "reject";
  selected_destination: "model_a" | "model_b" | "none";
  routing_status: "routed" | "rejected" | "model_unavailable" | "error";
  model_configured: boolean;
  reason: string;
  created_at: string | null;
}

export interface ScreeningValidationResponse {
  status: "success" | "rejected";
  scan_id: number | null;
  modality: "fundus" | "front_eye" | "reject";
  accepted: boolean;
  eye_score: number;
  threshold: number;
  probabilities: ModalityProbabilities;
  quality_check: "completed" | "not_applicable" | "pending_separate_validator";
  quality_status: "GOOD" | "USABLE" | "REJECT" | null;
  quality_label: string | null;
  quality_accepted: boolean | null;
  quality_warning: string | null;
  quality_probabilities: Record<string, number> | null;
  quality_metrics: Record<string, string | number> | null;
  quality_reasons: string[];
  screening_eligible: boolean;
  reject_reason: string | null;
  authenticity_status?: "not_verified";
  routing: ScreeningRoutingResult | null;
  message: string;
}

export interface RecentScanItem {
  id: number;
  image_type: "fundus" | "front_eye" | null;
  eye_side: "left" | "right" | "unknown";
  validation_status: "pending" | "accepted" | "rejected";
  validation_label: string | null;
  validation_confidence: number | null;
  reject_reason: string | null;
  quality_score: number | null;
  uploaded_at: string | null;
  routing_destination: string | null;
  routing_status: string | null;
}

export interface PatientScreeningSummary {
  total_scans: number;
  accepted_scans: number;
  rejected_scans: number;
  recent_scans: RecentScanItem[];
}

export type ScreeningApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; code: string; message: string; status: number };

async function parseJsonSafe(res: Response): Promise<Record<string, unknown> | null> {
  try {
    return (await res.json()) as Record<string, unknown>;
  } catch {
    return null;
  }
}

export async function validateScreeningImage(
  formData: FormData
): Promise<ScreeningApiResult<ScreeningValidationResponse>> {
  try {
    const response = await apiFetch("/api/patient/screening/validate/", {
      method: "POST",
      body: formData,
    });

    const data = await parseJsonSafe(response);
    if (!response.ok || !data) {
      return {
        ok: false,
        status: response.status,
        code: typeof data?.code === "string" ? data.code : "validation_failed",
        message:
          typeof data?.message === "string"
            ? data.message
            : "Unable to validate image right now. Please try again.",
      };
    }

    return {
      ok: true,
      data: data as unknown as ScreeningValidationResponse,
    };
  } catch {
    return {
      ok: false,
      status: 0,
      code: "network_error",
      message: "Network error while uploading image. Please check your connection and retry.",
    };
  }
}

export interface AnalysisConsent {
  granted: boolean;
  version: string;
  granted_at: string | null;
  current_version: string;
}

function consentResult(
  response: Response,
  data: Record<string, unknown> | null
): ScreeningApiResult<AnalysisConsent> {
  if (!response.ok || !data) {
    return {
      ok: false,
      status: response.status,
      code: typeof data?.code === "string" ? data.code : "consent_error",
      message:
        typeof data?.message === "string"
          ? data.message
          : "Unable to record your consent right now. Please try again.",
    };
  }
  const consent = (data.consent ?? data) as unknown as AnalysisConsent;
  return { ok: true, data: consent };
}

export async function getAnalysisConsent(): Promise<
  ScreeningApiResult<AnalysisConsent>
> {
  try {
    const response = await apiFetch("/api/patient/consent/analysis/");
    return consentResult(response, await parseJsonSafe(response));
  } catch {
    return {
      ok: false,
      status: 0,
      code: "network_error",
      message: "Network error while checking your consent. Please retry.",
    };
  }
}

export async function grantAnalysisConsent(): Promise<
  ScreeningApiResult<AnalysisConsent>
> {
  try {
    const response = await apiFetch("/api/patient/consent/analysis/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ acknowledged: true }),
    });
    return consentResult(response, await parseJsonSafe(response));
  } catch {
    return {
      ok: false,
      status: 0,
      code: "network_error",
      message: "Network error while recording your consent. Please retry.",
    };
  }
}

export interface ScreeningUploadRecord {
  id: number;
  image_type: "fundus" | "front_eye";
  eye_side: "left" | "right" | "unknown";
  mime_type: string;
  file_size_bytes: number;
  uploaded_at: string;
}

/**
 * Stores an eye image on the backend (S2-17) with real upload progress.
 * Uses XMLHttpRequest because fetch cannot report upload progress (S2-18).
 */
export async function uploadScreeningImage(
  formData: FormData,
  onProgress?: (percent: number) => void
): Promise<ScreeningApiResult<ScreeningUploadRecord>> {
  try {
    const csrfToken = await ensureCsrfCookie();
    const response = await new Promise<{ status: number; body: unknown }>(
      (resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/patient/screening/upload/");
        xhr.withCredentials = true;
        if (csrfToken) {
          xhr.setRequestHeader("X-CSRFToken", csrfToken);
        }
        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable && onProgress) {
            onProgress(
              Math.min(100, Math.round((event.loaded / event.total) * 100))
            );
          }
        };
        xhr.onload = () => {
          let body: unknown = null;
          try {
            body = JSON.parse(xhr.responseText) as unknown;
          } catch {
            body = null;
          }
          resolve({ status: xhr.status, body });
        };
        xhr.onerror = () => reject(new Error("network_error"));
        xhr.send(formData);
      }
    );

    const data = (response.body ?? null) as Record<string, unknown> | null;
    if (response.status < 200 || response.status >= 300 || !data) {
      return {
        ok: false,
        status: response.status,
        code: typeof data?.code === "string" ? data.code : "upload_failed",
        message:
          typeof data?.message === "string"
            ? data.message
            : "The image could not be uploaded. Please try again.",
      };
    }
    const upload = (data.upload ?? data) as unknown as ScreeningUploadRecord;
    return { ok: true, data: upload };
  } catch {
    return {
      ok: false,
      status: 0,
      code: "network_error",
      message: "Network error while uploading your image. Please retry.",
    };
  }
}

export async function getPatientScreeningSummary(): Promise<
  ScreeningApiResult<PatientScreeningSummary>
> {  try {
    const response = await apiFetch("/api/patient/screening/summary/");
    const data = await parseJsonSafe(response);
    if (!response.ok || !data) {
      return {
        ok: false,
        status: response.status,
        code: typeof data?.code === "string" ? data.code : "summary_error",
        message:
          typeof data?.message === "string"
            ? data.message
            : "Unable to load screening summary.",
      };
    }
    return {
      ok: true,
      data: data as unknown as PatientScreeningSummary,
    };
  } catch {
    return {
      ok: false,
      status: 0,
      code: "network_error",
      message: "Network error while loading screening summary.",
    };
  }
}
