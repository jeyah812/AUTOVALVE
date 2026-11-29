import { useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, Sparkles } from "lucide-react";
import { autoValueApi } from "../api/client";
import type {
  AiOnlyAppraisalReport,
  MetadataResponse,
  VehicleSpecificationInput,
  VehicleView,
} from "../api/types";
import type { BackendHealthState } from "../components/BackendStatusBadge";
import { AiDemoReportStep } from "../components/appraisal/AiDemoReportStep";
import {
  ImageUploadStep,
  type SelectedUploadItem,
} from "../components/appraisal/ImageUploadStep";
import { VehicleSpecsStep } from "../components/appraisal/VehicleSpecsStep";

type AiDemoStep = 1 | 2 | 3 | 4;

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

const DEMO_STEPS: Array<{ step: AiDemoStep; label: string; subtitle: string }> = [
  { step: 1, label: "Vehicle Details", subtitle: "Tier 1 specs" },
  { step: 2, label: "Upload Images", subtitle: "Multi-angle photos" },
  { step: 3, label: "AI Analysis", subtitle: "YOLO + Gemini" },
  { step: 4, label: "Provisional Report", subtitle: "Adjusted valuation" },
];

export interface AiDemoAppraisalPageProps {
  healthState: BackendHealthState;
}

export function AiDemoAppraisalPage({
  healthState,
}: AiDemoAppraisalPageProps): JSX.Element {
  const [metadata, setMetadata] = useState<MetadataResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [metaLoading, setMetaLoading] = useState(true);

  const [step, setStep] = useState<AiDemoStep>(1);
  const [spec, setSpec] = useState<VehicleSpecificationInput>(DEFAULT_SPEC);
  const [uploadItems, setUploadItems] = useState<SelectedUploadItem[]>([]);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [report, setReport] = useState<AiOnlyAppraisalReport | null>(null);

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

  async function handleRunAiDemo() {
    setRunning(true);
    setRunError(null);
    setStep(3);
    try {
      const result = await autoValueApi.runAiDemoAppraisal({
        spec,
        files: uploadItems.map((item) => ({ file: item.file, view: item.view })),
      });
      setReport(result);
      setStep(4);
    } catch (err) {
      setRunError(
        err instanceof Error ? err.message : "AI-only demo appraisal failed."
      );
      setStep(2);
    } finally {
      setRunning(false);
    }
  }

  function handleStartNew() {
    setUploadItems((prev) => {
      for (const item of prev) URL.revokeObjectURL(item.previewUrl);
      return [];
    });
    setReport(null);
    setRunError(null);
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
      {/* AI-Only Demo Mode Banner + 4-stage progress bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-4 print:hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="inline-flex items-center gap-2 text-blue-700 font-semibold">
            <Sparkles className="h-4 w-4" />
            <span>
              AI-Only Demo Workflow (`AI_ONLY_DEMO`) — Automated CatBoost + YOLO11s + Gemini
              Provisional Valuation
            </span>
          </div>
          <span className="text-slate-500">
            Legacy human-review governance remains isolated at /appraisals/new
          </span>
        </div>

        <ol className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {DEMO_STEPS.map((item) => {
            const done = item.step < step;
            const current = item.step === step;
            return (
              <li
                key={item.step}
                className={`flex items-center gap-3 rounded-lg px-3 py-2 border ${
                  current
                    ? "bg-blue-50 border-blue-300 text-blue-950"
                    : done
                    ? "bg-emerald-50/70 border-emerald-200 text-emerald-900"
                    : "bg-slate-50 border-slate-200 text-slate-500"
                }`}
              >
                <span
                  className={`h-7 w-7 rounded-full text-xs font-bold flex items-center justify-center shrink-0 ${
                    current
                      ? "bg-blue-600 text-white"
                      : done
                      ? "bg-emerald-600 text-white"
                      : "bg-slate-200 text-slate-600"
                  }`}
                >
                  {done ? <CheckCircle2 className="h-4 w-4" /> : item.step}
                </span>
                <div className="min-w-0">
                  <div className="text-xs font-semibold truncate">{item.label}</div>
                  <div className="text-[11px] opacity-80 truncate">{item.subtitle}</div>
                </div>
              </li>
            );
          })}
        </ol>
      </div>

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
          submitting={running}
          submitError={runError}
          onAddFileForSlot={handleAddFileForSlot}
          onReplaceItem={handleReplaceItem}
          onRemoveItem={handleRemoveItem}
          onChangeView={handleChangeView}
          onBack={() => setStep(1)}
          onAnalyse={handleRunAiDemo}
        />
      )}

      {step === 3 && (
        <section className="bg-white border border-slate-200 rounded-xl p-8 shadow-sm text-center space-y-5">
          <div className="h-14 w-14 rounded-full bg-blue-50 border border-blue-200 text-blue-600 mx-auto flex items-center justify-center">
            <Loader2 className="h-7 w-7 animate-spin" />
          </div>
          <div className="space-y-1.5">
            <h2 className="text-xl font-bold text-slate-900">
              Running AI-Only Valuation Pipeline…
            </h2>
            <p className="text-xs text-slate-600 max-w-lg mx-auto leading-relaxed">
              Executing CatBoost INR baseline pricing, CarDD YOLO11s damage perception, Gemini
              multimodal defect assessment, provisional deduction validation, and report generation.
            </p>
          </div>
        </section>
      )}

      {step === 4 && report && (
        <AiDemoReportStep report={report} onStartNew={handleStartNew} />
      )}
    </div>
  );
}
