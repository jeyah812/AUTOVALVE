import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, Loader2 } from "lucide-react";
import { autoValueApi } from "../api/client";
import type {
  AppraisalSessionResponse,
  FinalAppraisalReport,
  HumanReviewResult,
  MetadataResponse,
} from "../api/types";
import { FinalReportStep } from "../components/appraisal/FinalReportStep";
import { ProcessingReviewStep } from "../components/appraisal/ProcessingReviewStep";
import { WizardStepper } from "../components/appraisal/WizardStepper";
import { useSessionRegistry } from "../context/SessionRegistryContext";

export function SessionAppraisalPage(): JSX.Element {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();
  const { upsertSession, updateSessionWithReview, updateSessionWithReport } =
    useSessionRegistry();

  const [session, setSession] = useState<AppraisalSessionResponse | null>(null);
  const [metadata, setMetadata] = useState<MetadataResponse | null>(null);
  const [viewMode, setViewMode] = useState<"review" | "report">("review");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!sessionId) return;
    const controller = new AbortController();
    setLoading(true);
    Promise.all([
      autoValueApi.getSession(sessionId, controller.signal),
      autoValueApi.getMetadata(controller.signal),
    ])
      .then(([sessionData, metaData]) => {
        upsertSession(sessionData);
        setSession(sessionData);
        setMetadata(metaData);
        setViewMode(sessionData.final_report ? "report" : "review");
        setError(null);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error ? err.message : "Unable to load appraisal session."
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [sessionId, upsertSession]);

  function handleReviewSubmitted(result: HumanReviewResult) {
    updateSessionWithReview(result.session_id, result);
    setSession((prev) =>
      prev
        ? {
            ...prev,
            review_status: result.review_status,
            assessment_state: result.assessment_state,
            pending_detection_ids: result.pending_detection_ids,
            latest_result: result,
            final_report: null,
          }
        : prev
    );
  }

  function handleFinalized(report: FinalAppraisalReport) {
    updateSessionWithReport(report.session_id, report);
    setSession((prev) =>
      prev
        ? {
            ...prev,
            review_status: report.review_status,
            assessment_state: report.assessment_state,
            pending_detection_ids: [],
            final_report: report,
          }
        : prev
    );
    setViewMode("report");
  }

  if (loading) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-10 flex items-center justify-center gap-3 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        <span>Fetching live session state from backend…</span>
      </div>
    );
  }

  if (error || !session || !metadata) {
    return (
      <div className="space-y-4">
        <div
          role="alert"
          className="bg-rose-50 border border-rose-200 rounded-xl p-6 flex items-start gap-3 text-rose-900"
        >
          <AlertCircle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
          <div className="text-sm space-y-1">
            <div className="font-semibold">Appraisal Session Unavailable</div>
            <p className="text-rose-800">{error ?? "Session could not be found."}</p>
          </div>
        </div>
        <Link
          to="/appraisals/history"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Return to Session Ledger</span>
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <WizardStepper
        currentStep={viewMode === "report" && session.final_report ? 4 : 3}
      />

      {viewMode === "report" && session.final_report ? (
        <FinalReportStep
          report={session.final_report}
          uploadedImages={session.uploaded_images}
          onStartNew={() => navigate("/appraisals/new")}
          onBackToReview={() => setViewMode("review")}
        />
      ) : (
        <ProcessingReviewStep
          session={session}
          metadata={metadata}
          onReviewSubmitted={handleReviewSubmitted}
          onFinalized={handleFinalized}
          onOpenReport={() => setViewMode("report")}
        />
      )}
    </div>
  );
}
