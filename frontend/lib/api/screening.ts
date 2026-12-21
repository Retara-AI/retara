import { apiFetch } from "@/lib/api/auth";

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
  quality_check: "pending_separate_validator";
  screening_eligible: boolean;
  reject_reason: string | null;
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

export async function getPatientScreeningSummary(): Promise<
  ScreeningApiResult<PatientScreeningSummary>
> {
  try {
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
