import { useEffect, useRef, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import { autoValueApi } from "../api/client";
import type {
  AppraisalSessionResponse,
  FinalAppraisalReport,
  HumanReviewResult,
  MetadataResponse,
  VehicleSpecificationInput,
  VehicleView,
} from "../api/types";
import type { BackendHealthState } from "../components/BackendStatusBadge";
import { FinalReportStep } from "../components/appraisal/FinalReportStep";
import {
  ImageUploadStep,
  type SelectedUploadItem,
} from "../components/appraisal/ImageUploadStep";
import { ProcessingReviewStep } from "../components/appraisal/ProcessingReviewStep";
import { VehicleSpecsStep } from "../components/appraisal/VehicleSpecsStep";
import {
  WizardStepper,
  type WizardStepNumber,
} from "../components/appraisal/WizardStepper";
import { useSessionRegistry } from "../context/SessionRegistryContext";

const DEFAULT_SPEC: VehicleSpecificationInput = {
  brand: "Maruti",
  model: "Swift",
  vehicle_age: 5,
  km_driven: 42000,
  seller_type: "Individual",
  fuel_type: "Petrol",
  transmission_type: "Manual",
  mileage: null,
  engine: null,
  max_power: null,
  seats: null,
};

export interface NewAppraisalPageProps {
  healthState: BackendHealthState;
}

export function NewAppraisalPage({ healthState }: NewAppraisalPageProps): JSX.Element {
  const { upsertSession, updateSessionWithReview, updateSessionWithReport } =
    useSessionRegistry();

  const [metadata, setMetadata] = useState<MetadataResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [metaLoading, setMetaLoading] = useState(true);

  const [step, setStep] = useState<WizardStepNumber>(1);
  const [spec, setSpec] = useState<VehicleSpecificationInput>(DEFAULT_SPEC);
  const [uploadItems, setUploadItems] = useState<SelectedUploadItem[]>([]);
  const [creatingSession, setCreatingSession] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [activeSession, setActiveSession] = useState<AppraisalSessionResponse | null>(null);

  const uploadItemsRef = useRef<SelectedUploadItem[]>(uploadItems);
  uploadItemsRef.current = uploadItems;

  useEffect(() => {
    const controller = new AbortController();
    setMetaLoading(true);
    autoValueApi
      .getMetadata(controller.signal)
      .then((data) => {
        setMetadata(data);
        setMetaError(null);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setMetaError(
            err instanceof Error ? err.message : "Failed to load /api/metadata."
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setMetaLoading(false);
        }
      });
    return () => controller.abort();
  }, [healthState.status]);

  useEffect(() => {
    return () => {
      for (const item of uploadItemsRef.current) {
        URL.revokeObjectURL(item.previewUrl);
      }
    };
  }, []);

  function clearAllUploads() {
    setUploadItems((prev) => {
      for (const item of prev) {
        URL.revokeObjectURL(item.previewUrl);
      }
      return [];
    });
  }

  function handleAddFileForSlot(file: File, view: VehicleView) {
    const url = URL.createObjectURL(file);
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setUploadItems((prev) => [...prev, { id, file, view, previewUrl: url }]);
  }

  function handleReplaceItem(id: string, file: File) {
    const nextUrl = URL.createObjectURL(file);
    setUploadItems((prev) =>
      prev.map((item) => {
        if (item.id !== id) return item;
        URL.revokeObjectURL(item.previewUrl);
        return { ...item, file, previewUrl: nextUrl };
      })
    );
  }

  function handleRemoveItem(id: string) {
    setUploadItems((prev) => {
      const target = prev.find((i) => i.id === id);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((i) => i.id !== id);
    });
  }

  function handleChangeView(id: string, view: VehicleView) {
    setUploadItems((prev) =>
      prev.map((item) => (item.id === id ? { ...item, view } : item))
    );
  }

  async function handleAnalyse() {
    setCreatingSession(true);
    setCreateError(null);
    try {
      const created = await autoValueApi.createSession({
        spec,
        files: uploadItems.map((item) => ({ file: item.file, view: item.view })),
        actor: "web_appraiser",
      });
      upsertSession(created);
      setActiveSession(created);
      setStep(3);
    } catch (err) {
      setCreateError(
        err instanceof Error ? err.message : "Failed to start appraisal session."
      );
    } finally {
      setCreatingSession(false);
    }
  }

  function handleReviewSubmitted(result: HumanReviewResult) {
    updateSessionWithReview(result.session_id, result);
    setActiveSession((prev) =>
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
    setActiveSession((prev) =>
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
    setStep(4);
  }

  function handleStartNew() {
    clearAllUploads();
    setActiveSession(null);
    setCreateError(null);
    setSpec(DEFAULT_SPEC);
    setStep(1);
  }

  if (metaLoading) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-10 flex items-center justify-center gap-3 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        <span>Loading canonical vehicle metadata from /api/metadata…</span>
      </div>
    );
  }

  if (metaError || !metadata) {
    return (
      <div
        role="alert"
        className="bg-rose-50 border border-rose-200 rounded-xl p-6 flex items-start gap-3 text-rose-900"
      >
        <AlertCircle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
        <div className="text-sm space-y-1">
          <div className="font-semibold">Unable to load vehicle intake metadata</div>
          <p className="text-rose-800">{metaError ?? "Backend metadata unavailable."}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <WizardStepper currentStep={step} />

      {step === 1 && (
        <VehicleSpecsStep
          metadata={metadata}
          initialSpec={spec}
          onNext={(validatedSpec) => {
            setSpec(validatedSpec);
            setStep(2);
          }}
        />
      )}

      {step === 2 && (
        <ImageUploadStep
          availableViews={metadata.vehicle_views}
          items={uploadItems}
          perceptionConfigured={healthState.health?.perception_configured ?? null}
          submitting={creatingSession}
          submitError={createError}
          onAddFileForSlot={handleAddFileForSlot}
          onReplaceItem={handleReplaceItem}
          onRemoveItem={handleRemoveItem}
          onChangeView={handleChangeView}
          onBack={() => setStep(1)}
          onAnalyse={handleAnalyse}
        />
      )}

      {step === 3 && activeSession && (
        <ProcessingReviewStep
          session={activeSession}
          metadata={metadata}
          onReviewSubmitted={handleReviewSubmitted}
          onFinalized={handleFinalized}
          onOpenReport={() => setStep(4)}
        />
      )}

      {step === 4 && activeSession?.final_report && (
        <FinalReportStep
          report={activeSession.final_report}
          uploadedImages={activeSession.uploaded_images}
          onStartNew={handleStartNew}
          onBackToReview={() => setStep(3)}
        />
      )}
    </div>
  );
}
