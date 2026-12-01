import {
  AlertTriangle,
  Car,
  CheckCircle2,
  Cpu,
  Eye,
  PlusCircle,
  Printer,
  ShieldAlert,
  Sparkles,
  Wrench,
} from "lucide-react";
import { resolveApiUrl } from "../../api/client";
import type { AiGeminiCallStatus, AiOnlyAppraisalReport } from "../../api/types";
import {
  formatDamageClassLabel,
  formatInr,
  formatSeverityLabel,
  formatViewLabel,
  getSeverityBadgeClasses,
} from "../../utils/formatters";
import { MarkdownNarrative } from "../MarkdownNarrative";

export interface AiDemoReportStepProps {
  report: AiOnlyAppraisalReport;
  onStartNew: () => void;
}

function GeminiStatusPill({
  status,
  requestedModel,
  modelUsed,
}: {
  status: AiGeminiCallStatus;
  requestedModel: string;
  modelUsed: string | null;
}): JSX.Element {
  const isLive = status === "GEMINI_LIVE";
  return (
    <span
      className={`px-2.5 py-0.5 rounded-full border text-xs font-medium ${
        isLive
          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
          : "bg-amber-50 text-amber-800 border-amber-200"
      }`}
    >
      {isLive
        ? `Gemini Live (${modelUsed ?? requestedModel})`
        : "Deterministic Fallback (Gemini Unavailable)"}
    </span>
  );
}

interface DeductionBasisMeta {
  label: string;
  badgeClasses: string;
  summary: string;
  isFallbackInvolved: boolean;
}

function getDeductionBasisMeta(
  basis?: string,
  hasFallbackFlag?: boolean
): DeductionBasisMeta {
  switch (basis) {
    case "gemini_live":
      return {
        label: "Live Gemini Assessment",
        badgeClasses: "bg-emerald-50 text-emerald-800 border-emerald-200",
        summary:
          "Deductions reflect live Gemini multimodal assessment (provisional AI guidance, not verified workshop quotes).",
        isFallbackInvolved: Boolean(hasFallbackFlag),
      };
    case "heuristic_fallback":
      return {
        label: "Deterministic Heuristic Fallback",
        badgeClasses: "bg-amber-50 text-amber-900 border-amber-300",
        summary:
          "Deductions use deterministic heuristic fallback estimates rather than live Gemini output. Heuristic estimates are non-empirical and are NOT verified workshop repair costs.",
        isFallbackInvolved: true,
      };
    case "mixed":
      return {
        label: "Mixed (Live Gemini + Heuristic Fallback)",
        badgeClasses: "bg-amber-50 text-amber-900 border-amber-300",
        summary:
          "Provisional deduction combines live Gemini assessments with deterministic heuristic fallback estimates for omitted candidate(s). Heuristic values are non-empirical and are NOT verified workshop repair costs.",
        isFallbackInvolved: true,
      };
    case "none":
      return {
        label: "No Damage Deductions",
        badgeClasses: "bg-slate-100 text-slate-700 border-slate-200",
        summary: "No damage deductions were applied to the CatBoost baseline.",
        isFallbackInvolved: false,
      };
    default: {
      const normalized =
        typeof basis === "string" && basis.trim() ? basis.trim() : "unspecified";
      return {
        label: `Provenance: ${normalized}`,
        badgeClasses: "bg-slate-100 text-slate-700 border-slate-300",
        summary: hasFallbackFlag
          ? "Provisional deductions include deterministic heuristic fallback estimates, which are NOT verified workshop repair costs."
          : "Deduction provenance metadata unavailable or unrecognized.",
        isFallbackInvolved: Boolean(hasFallbackFlag),
      };
    }
  }
}

function AssessmentSourceBadge({ source }: { source?: string }): JSX.Element {
  if (source === "gemini_live") {
    return (
      <span className="text-[11px] font-medium px-2 py-0.5 rounded-full border bg-emerald-50 text-emerald-800 border-emerald-200">
        Source: Live Gemini
      </span>
    );
  }
  if (source === "heuristic_fallback") {
    return (
      <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full border bg-amber-50 text-amber-900 border-amber-300">
        Source: Heuristic Fallback (Not Verified)
      </span>
    );
  }
  const label = typeof source === "string" && source.trim() ? source.trim() : "Unspecified";
  return (
    <span className="text-[11px] font-medium px-2 py-0.5 rounded-full border bg-slate-100 text-slate-700 border-slate-300">
      Source: {label}
    </span>
  );
}

export function AiDemoReportStep({
  report,
  onStartNew,
}: AiDemoReportStepProps): JSX.Element {
  const features = report.tier1_pricing.features_used;
  const brand = String(features.brand ?? "Vehicle");
  const model = String(features.model ?? "");
  const detections = report.detection_batch?.detections ?? [];
  const assessments = report.damage_assessment.assessments;
  const pv = report.provisional_valuation;
  const basisMeta = getDeductionBasisMeta(
    pv.deduction_basis,
    pv.has_fallback_heuristic_estimates
  );

  return (
    <div className="space-y-6">
      {/* Top Action Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white border border-slate-200 rounded-xl p-4 shadow-sm print:hidden">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <Sparkles className="h-4 w-4 text-blue-600" />
          <span>
            Mode: <span className="font-mono font-semibold text-slate-900">{report.workflow_mode}</span> ·
            Status: <span className="font-mono font-semibold text-blue-700">{pv.status}</span>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
          >
            <Printer className="h-4 w-4 text-blue-600" />
            <span>Print Report / Save PDF</span>
          </button>
          <button
            type="button"
            onClick={onStartNew}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 transition-colors"
          >
            <PlusCircle className="h-4 w-4" />
            <span>New AI-Only Appraisal</span>
          </button>
        </div>
      </div>

      {/* Main Report Sheet */}
      <article className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm space-y-6 print:border-slate-300 print:shadow-none">
        <header className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 border-b border-slate-200 pb-5">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-700">
              <Car className="h-4 w-4" />
              <span>AutoValue India • AI-Only Provisional Appraisal Report</span>
            </div>
            <h2 className="text-2xl font-bold text-slate-900 mt-1">
              {brand} {model} — AI Provisional Valuation
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Generated on {new Date(report.created_at).toLocaleString()} · Session{" "}
              <span className="font-mono">{report.session_id}</span>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="px-3 py-1 rounded-full border border-blue-200 bg-blue-50 text-blue-800 text-xs font-semibold">
              {pv.status}
            </span>
            <span className="px-3 py-1 rounded-full border border-slate-200 bg-slate-100 text-slate-700 text-xs font-medium">
              {report.workflow_mode}
            </span>
          </div>
        </header>

        {/* Explicit Provisional Disclaimer Banner */}
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 flex items-start gap-3 text-xs text-amber-950">
          <ShieldAlert className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold">AI-Estimated Provisional Notice</div>
            <p className="leading-relaxed">{pv.disclaimer}</p>
          </div>
        </div>

        {/* Price Breakdown: Original Base Price vs Total Deductions vs Provisional Adjusted Value */}
        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="rounded-xl bg-gradient-to-br from-[#0B1E3D] to-[#132E5C] text-white p-5 space-y-2">
            <div className="flex items-center justify-between text-xs text-blue-200 font-semibold uppercase tracking-wider">
              <span>1. CatBoost Base Price</span>
              <Cpu className="h-4 w-4" />
            </div>
            <div className="text-2xl sm:text-3xl font-bold">
              {formatInr(pv.predicted_base_price_inr)}
            </div>
            <div className="text-[11px] text-slate-300">
              Immutable baseline ({report.tier1_pricing.model_identifier})
            </div>
          </div>

          <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-5 space-y-2">
            <div className="flex items-center justify-between text-xs text-rose-800 font-semibold uppercase tracking-wider">
              <span>2. Total AI Deductions</span>
              <Wrench className="h-4 w-4" />
            </div>
            <div className="text-2xl sm:text-3xl font-bold text-rose-900">
              - {formatInr(pv.total_ai_estimated_deduction_inr)}
            </div>
            <div className="text-[11px] text-rose-800">
              Est. repair band: {formatInr(pv.total_repair_cost_min_inr)} –{" "}
              {formatInr(pv.total_repair_cost_max_inr)} ({pv.deduction_count_applied} counted
              {pv.duplicate_suppressed_count > 0
                ? `, ${pv.duplicate_suppressed_count} overlap suppressed`
                : ""}
              )
            </div>
            <div className="pt-1">
              <span
                data-testid="deduction-basis-badge"
                className={`inline-block px-2 py-0.5 rounded-full border text-[11px] font-semibold ${basisMeta.badgeClasses}`}
              >
                {basisMeta.label}
              </span>
            </div>
          </div>

          <div className="rounded-xl border-2 border-blue-300 bg-blue-50/70 p-5 space-y-2">
            <div className="flex items-center justify-between text-xs text-blue-900 font-semibold uppercase tracking-wider">
              <span>3. Provisional Adjusted Value</span>
              <CheckCircle2 className="h-4 w-4 text-blue-600" />
            </div>
            <div className="text-2xl sm:text-3xl font-bold text-slate-900">
              {formatInr(pv.provisional_adjusted_value_inr)}
            </div>
            <div className="text-[11px] text-blue-900 font-medium">
              Status: <span className="font-mono">{pv.status}</span>
              {pv.excessive_deduction_capped ? " · Floored at ₹0" : ""}
            </div>
          </div>
        </section>

        {report.tier1_pricing.is_out_of_vocabulary && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-950 flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
            <span>{report.tier1_pricing.out_of_vocabulary_warning}</span>
          </div>
        )}

        {/* Uploaded Images + YOLO Bounding Boxes */}
        {report.uploaded_images.length > 0 && (
          <section className="border-t border-slate-200 pt-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Eye className="h-4 w-4 text-blue-600" />
                <h3>Uploaded Photographs & Raw YOLO11s Bounding Boxes</h3>
              </div>
              <span className="text-xs font-mono text-slate-500">
                {report.cardd_model_identifier ?? "PERCEPTION_UNAVAILABLE"}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {report.uploaded_images.map((img) => {
                const imgDets = detections.filter((d) => d.image_id === img.image_id);
                return (
                  <div
                    key={img.image_id}
                    className="border border-slate-200 rounded-lg overflow-hidden bg-slate-50"
                  >
                    <div className="relative bg-slate-900">
                      <img
                        src={resolveApiUrl(img.image_url)}
                        alt={formatViewLabel(img.vehicle_view)}
                        className="w-full h-48 object-contain"
                      />
                      {imgDets.length > 0 && (
                        <svg
                          viewBox="0 0 1 1"
                          preserveAspectRatio="none"
                          className="absolute inset-0 w-full h-full pointer-events-none"
                        >
                          {imgDets.map((det) => {
                            const [x1, y1, x2, y2] = det.bbox_xyxy;
                            return (
                              <rect
                                key={det.detection_id}
                                x={x1}
                                y={y1}
                                width={Math.max(0.01, x2 - x1)}
                                height={Math.max(0.01, y2 - y1)}
                                fill="rgba(37, 99, 235, 0.16)"
                                stroke="#3B82F6"
                                strokeWidth="0.014"
                              />
                            );
                          })}
                        </svg>
                      )}
                    </div>
                    <div className="p-3 bg-white border-t border-slate-200 flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-900">
                        {formatViewLabel(img.vehicle_view)}
                      </span>
                      <span className="font-mono text-slate-500">
                        {imgDets.length} YOLO candidate(s)
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {/* Gemini Multimodal Damage Assessment Table / Cards */}
        <section className="border-t border-slate-200 pt-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-900">
              Gemini Damage Assessment & Estimated Repair Breakdown ({assessments.length})
            </h3>
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`px-2.5 py-0.5 rounded-full border text-xs font-medium ${basisMeta.badgeClasses}`}
              >
                {basisMeta.label}
              </span>
              <GeminiStatusPill
                status={report.damage_assessment.status}
                requestedModel={report.damage_assessment.requested_model}
                modelUsed={report.damage_assessment.model_used}
              />
            </div>
          </div>

          {basisMeta.isFallbackInvolved && (
            <div
              data-testid="heuristic-fallback-banner"
              className="rounded-lg border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950 flex items-start gap-2.5"
            >
              <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <div className="font-semibold">
                  Deterministic Heuristic Fallback Notice ({basisMeta.label})
                </div>
                <p className="leading-relaxed">{basisMeta.summary}</p>
              </div>
            </div>
          )}

          {report.damage_assessment.notice && (
            <div className="rounded-lg bg-slate-100 border border-slate-200 p-3 text-xs text-slate-700">
              {report.damage_assessment.notice}
            </div>
          )}

          {assessments.length === 0 ? (
            <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-900">
              No damage candidates were assessed; zero repair deduction applied.
            </div>
          ) : (
            <div className="space-y-3">
              {assessments.map((item) => (
                <div
                  key={item.damage_id}
                  className="rounded-xl border border-slate-200 p-4 bg-slate-50/70 space-y-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">
                        {formatDamageClassLabel(item.damage_category)}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${getSeverityBadgeClasses(
                          item.estimated_severity
                        )}`}
                      >
                        Gemini Severity: {formatSeverityLabel(item.estimated_severity)}
                      </span>
                      <AssessmentSourceBadge source={item.assessment_source} />
                      {item.yolo_confidence !== null && (
                        <span className="text-[11px] font-mono text-slate-600 bg-white border border-slate-200 px-2 py-0.5 rounded">
                          YOLO Conf: {(item.yolo_confidence * 100).toFixed(1)}%
                        </span>
                      )}
                      {item.is_duplicate && (
                        <span className="text-[11px] font-semibold text-amber-800 bg-amber-100 border border-amber-300 px-2 py-0.5 rounded">
                          Duplicate Suppressed (₹0 extra deduction)
                        </span>
                      )}
                    </div>

                    <div className="text-xs font-semibold text-slate-900">
                      Est. Repair: {formatInr(item.estimated_repair_cost_min)} –{" "}
                      {formatInr(item.estimated_repair_cost_max)} · Applied Deduction:{" "}
                      <span className="text-rose-700">{formatInr(item.applied_deduction)}</span>
                    </div>
                  </div>

                  <p className="text-xs text-slate-700">
                    <span className="font-semibold text-slate-900">Observations: </span>
                    {item.visual_observations}
                  </p>
                  <p className="text-xs text-slate-600">
                    <span className="font-semibold text-slate-800">Explanation: </span>
                    {item.explanation}
                  </p>
                  <p className="text-[11px] text-amber-900">
                    <span className="font-semibold">Uncertainty: </span>
                    {item.uncertainty}
                  </p>
                </div>
              ))}
            </div>
          )}

          {pv.validation_notes.length > 0 && (
            <div className="rounded-lg bg-blue-50 border border-blue-200 p-3 text-xs text-blue-950 space-y-1">
              <div className="font-semibold">Valuation Validation Notes</div>
              {pv.validation_notes.map((n, idx) => (
                <div key={idx}>• {n}</div>
              ))}
            </div>
          )}
        </section>

        {/* Preliminary + Final Gemini Explanations */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-5 border-t border-slate-200 pt-5">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Preliminary AI Damage Summary
              </h3>
              <GeminiStatusPill
                status={report.preliminary_explanation.status}
                requestedModel={report.preliminary_explanation.requested_model}
                modelUsed={report.preliminary_explanation.model_used}
              />
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <MarkdownNarrative content={report.preliminary_explanation.markdown} />
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Final AI Appraisal Explanation
              </h3>
              <GeminiStatusPill
                status={report.final_explanation.status}
                requestedModel={report.final_explanation.requested_model}
                modelUsed={report.final_explanation.model_used}
              />
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <MarkdownNarrative content={report.final_explanation.markdown} />
            </div>
          </div>
        </section>
      </article>
    </div>
  );
}
