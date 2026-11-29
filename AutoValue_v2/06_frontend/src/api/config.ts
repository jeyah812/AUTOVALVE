export const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

export const API_ENDPOINTS = {
  health: "/api/health",
  metadata: "/api/metadata",
  modelLabEvidence: "/api/model-lab/evidence",
  appraisalSessions: "/api/appraisals/sessions",
  appraisalSession: (sessionId: string) =>
    `/api/appraisals/sessions/${encodeURIComponent(sessionId)}`,
  appraisalReview: (sessionId: string) =>
    `/api/appraisals/sessions/${encodeURIComponent(sessionId)}/review`,
  appraisalFinalize: (sessionId: string) =>
    `/api/appraisals/sessions/${encodeURIComponent(sessionId)}/finalize`,
  aiDemoAppraisals: "/api/ai-demo/appraisals",
  aiDemoAppraisal: (sessionId: string) =>
    `/api/ai-demo/appraisals/${encodeURIComponent(sessionId)}`,
} as const;
