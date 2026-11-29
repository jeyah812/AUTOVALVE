import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import type {
  AppraisalSessionResponse,
  FinalAppraisalReport,
  HumanReviewResult,
} from "../api/types";

interface SessionRegistryValue {
  sessions: AppraisalSessionResponse[];
  latestSessionId: string | null;
  upsertSession: (session: AppraisalSessionResponse) => void;
  updateSessionWithReview: (sessionId: string, review: HumanReviewResult) => void;
  updateSessionWithReport: (sessionId: string, report: FinalAppraisalReport) => void;
  getTrackedSession: (sessionId: string) => AppraisalSessionResponse | undefined;
}

const SessionRegistryContext = createContext<SessionRegistryValue | null>(null);

export function SessionRegistryProvider({ children }: { children: ReactNode }): JSX.Element {
  const [sessions, setSessions] = useState<AppraisalSessionResponse[]>([]);

  const upsertSession = useCallback((session: AppraisalSessionResponse) => {
    setSessions((prev) => {
      const rest = prev.filter((item) => item.session_id !== session.session_id);
      return [session, ...rest];
    });
  }, []);

  const updateSessionWithReview = useCallback(
    (sessionId: string, review: HumanReviewResult) => {
      setSessions((prev) =>
        prev.map((item) =>
          item.session_id === sessionId
            ? {
                ...item,
                review_status: review.review_status,
                assessment_state: review.assessment_state,
                pending_detection_ids: review.pending_detection_ids,
                latest_result: review,
                final_report: null,
                updated_at: new Date().toISOString(),
              }
            : item
        )
      );
    },
    []
  );

  const updateSessionWithReport = useCallback(
    (sessionId: string, report: FinalAppraisalReport) => {
      setSessions((prev) =>
        prev.map((item) =>
          item.session_id === sessionId
            ? {
                ...item,
                review_status: report.review_status,
                assessment_state: report.assessment_state,
                pending_detection_ids: [],
                final_report: report,
                updated_at: report.created_at,
              }
            : item
        )
      );
    },
    []
  );

  const getTrackedSession = useCallback(
    (sessionId: string) => sessions.find((item) => item.session_id === sessionId),
    [sessions]
  );

  const latestSessionId = sessions.length > 0 ? sessions[0].session_id : null;

  return (
    <SessionRegistryContext.Provider
      value={{
        sessions,
        latestSessionId,
        upsertSession,
        updateSessionWithReview,
        updateSessionWithReport,
        getTrackedSession,
      }}
    >
      {children}
    </SessionRegistryContext.Provider>
  );
}

export function useSessionRegistry(): SessionRegistryValue {
  const ctx = useContext(SessionRegistryContext);
  if (!ctx) {
    throw new Error("useSessionRegistry must be used inside SessionRegistryProvider");
  }
  return ctx;
}
