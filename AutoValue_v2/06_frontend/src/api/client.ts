import { API_BASE_URL, API_ENDPOINTS } from "./config";
import type {
  AiOnlyAppraisalReport,
  AppraisalSessionResponse,
  FinalAppraisalReport,
  HealthResponse,
  HumanReviewResult,
  MetadataResponse,
  ModelLabEvidenceResponse,
  ReviewSubmissionRequest,
  VehicleSpecificationInput,
  VehicleView,
} from "./types";

export class ApiClientError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiClientError";
    this.status = status;
    this.detail = detail;
  }
}

export function resolveApiUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) {
    return pathOrUrl;
  }
  const normalizedPath = pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`;
  return `${API_BASE_URL}${normalizedPath}`;
}

async function requestJson<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const response = await fetch(resolveApiUrl(path), init);
  if (!response.ok) {
    let detail = `HTTP ${response.status} ${response.statusText}`;
    try {
      const errorBody = (await response.json()) as { detail?: unknown };
      if (typeof errorBody.detail === "string" && errorBody.detail.trim()) {
        detail = errorBody.detail;
      }
    } catch {
      // Keep status text fallback when body is not JSON.
    }
    throw new ApiClientError(response.status, detail);
  }
  return (await response.json()) as T;
}

export const autoValueApi = {
  getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    return requestJson<HealthResponse>(API_ENDPOINTS.health, { signal });
  },

  getMetadata(signal?: AbortSignal): Promise<MetadataResponse> {
    return requestJson<MetadataResponse>(API_ENDPOINTS.metadata, { signal });
  },

  getModelLabEvidence(signal?: AbortSignal): Promise<ModelLabEvidenceResponse> {
    return requestJson<ModelLabEvidenceResponse>(API_ENDPOINTS.modelLabEvidence, {
      signal,
    });
  },

  createSession(params: {
    spec: VehicleSpecificationInput;
    files?: Array<{ file: File; view: VehicleView }>;
    confThreshold?: number;
    actor?: string;
  }): Promise<AppraisalSessionResponse> {
    const formData = new FormData();
    formData.append("spec_json", JSON.stringify(params.spec));
    const items = params.files ?? [];
    formData.append(
      "views_json",
      JSON.stringify(items.map((item) => item.view))
    );
    if (params.confThreshold !== undefined) {
      formData.append("conf_threshold", String(params.confThreshold));
    }
    if (params.actor) {
      formData.append("actor", params.actor);
    }
    for (const item of items) {
      formData.append("images", item.file);
    }
    return requestJson<AppraisalSessionResponse>(API_ENDPOINTS.appraisalSessions, {
      method: "POST",
      body: formData,
    });
  },

  getSession(
    sessionId: string,
    signal?: AbortSignal
  ): Promise<AppraisalSessionResponse> {
    return requestJson<AppraisalSessionResponse>(
      API_ENDPOINTS.appraisalSession(sessionId),
      { signal }
    );
  },

  submitReview(
    sessionId: string,
    payload: ReviewSubmissionRequest
  ): Promise<HumanReviewResult> {
    return requestJson<HumanReviewResult>(API_ENDPOINTS.appraisalReview(sessionId), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  finalizeAppraisal(sessionId: string): Promise<FinalAppraisalReport> {
    return requestJson<FinalAppraisalReport>(
      API_ENDPOINTS.appraisalFinalize(sessionId),
      { method: "POST" }
    );
  },

  runAiDemoAppraisal(params: {
    spec: VehicleSpecificationInput;
    files?: Array<{ file: File; view: VehicleView }>;
    confThreshold?: number;
  }): Promise<AiOnlyAppraisalReport> {
    const formData = new FormData();
    formData.append("spec_json", JSON.stringify(params.spec));
    const items = params.files ?? [];
    formData.append(
      "views_json",
      JSON.stringify(items.map((item) => item.view))
    );
    if (params.confThreshold !== undefined) {
      formData.append("conf_threshold", String(params.confThreshold));
    }
    for (const item of items) {
      formData.append("images", item.file);
    }
    return requestJson<AiOnlyAppraisalReport>(API_ENDPOINTS.aiDemoAppraisals, {
      method: "POST",
      body: formData,
    });
  },

  getAiDemoAppraisal(
    sessionId: string,
    signal?: AbortSignal
  ): Promise<AiOnlyAppraisalReport> {
    return requestJson<AiOnlyAppraisalReport>(
      API_ENDPOINTS.aiDemoAppraisal(sessionId),
      { signal }
    );
  },
};
