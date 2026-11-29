import {
  AlertTriangle,
  Car,
  CheckCircle2,
  Info,
  PlusCircle,
  Printer,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";
import { resolveApiUrl } from "../../api/client";
import type {
  FinalAppraisalReport,
  UploadedImageSummary,
} from "../../api/types";
import {
  formatDamageClassLabel,
  formatInr,
  formatSeverityLabel,
  formatViewLabel,
  getAssessmentStateMeta,
  getReviewStatusMeta,
  getSeverityBadgeClasses,
} from "../../utils/formatters";
import { MarkdownNarrative } from "../MarkdownNarrative";

export interface FinalReportStepProps {
  report: FinalAppraisalReport;
  uploadedImages: UploadedImageSummary[];
  onStartNew: () => void;
  onBackToReview?: () => void;
}

export function FinalReportStep({
  report,
  uploadedImages,
  onStartNew,
  onBackToReview,
}: FinalReportStepProps): JSX.Element {
  const features = report.tier1_pricing.features_used;
  const brand = String(features.brand ?? "Vehicle");
  const model = String(features.model ?? "");
  const vehicleAge = features.vehicle_age;
  const kmDriven = features.km_driven;
  const fuelType = features.fuel_type;
  const transmission = features.transmission_type;
  const sellerType = features.seller_type;

  const assessmentMeta = getAssessmentStateMeta(report.assessment_state);
  const reviewMeta = getReviewStatusMeta(report.review_status);

  const hasValidAdjustedRange =
    report.indicative_valuation.min_adjusted_price_inr !== null &&
    report.indicative_valuation.max_adjusted_price_inr !== null;

  const unverifiedCosts = report.tier3_repair_estimate.unverified_reference_costs;

  return (
    <div className="space-y-6">
      {/* Top Action Strip (hidden on print) */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white border border-slate-200 rounded-xl p-4 shadow-sm print:hidden">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <ShieldCheck className="h-4 w-4 text-emerald-600" />
          <span>
            Governance Audited · Appraisal ID{" "}
            <span className="font-mono text-slate-900">{report.appraisal_id}</span>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {onBackToReview && (
            <button
              type="button"
              onClick={onBackToReview}
              className="px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Back to Review State
            </button>
          )}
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
            <span>New Valuation</span>
          </button>
        </div>
      </div>

      {/* Main Valuation Report Card */}
      <article className="bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm space-y-6 print:border-slate-300 print:shadow-none">
        {/* Report Header */}
        <header className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 border-b border-slate-200 pb-5">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-blue-700">
              <Car className="h-4 w-4" />
              <span>AutoValue India • Official Appraisal Report</span>
            </div>
            <h2 className="text-2xl font-bold text-slate-900 mt-1">
              {brand} {model} Valuation Result
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Finalized on {new Date(report.created_at).toLocaleString()} · Session{" "}
              <span className="font-mono">{report.session_id}</span>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`px-3 py-1 rounded-full border text-xs font-semibold ${reviewMeta.classes}`}
            >
              {reviewMeta.label}
            </span>
            <span
              className={`px-3 py-1 rounded-full border text-xs font-semibold ${assessmentMeta.classes}`}
            >
              {assessmentMeta.label}
            </span>
          </div>
        </header>

        {/* Tier 1 Predicted Base Price + Indicative Adjusted Valuation */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-6 rounded-xl bg-gradient-to-br from-[#0B1E3D] to-[#132E5C] text-white p-6 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-blue-200">
                Tier 1 • Undamaged Base Valuation
              </span>
              <span className="px-2 py-0.5 rounded bg-white/10 text-[11px] font-mono text-blue-100">
                {report.tier1_pricing.currency}
              </span>
            </div>
            <div className="text-3xl sm:text-4xl font-bold tracking-tight">
              {formatInr(report.tier1_pricing.predicted_base_price)}
            </div>
            <div className="text-xs text-slate-300 space-y-1">
              <div>
                Model:{" "}
                <span className="font-mono text-white">
                  {report.tier1_pricing.model_identifier}
                </span>{" "}
                ({report.tier1_pricing.inference_time_ms.toFixed(1)} ms)
              </div>
              <div>
                Interval Status:{" "}
                <span className="font-mono text-blue-200">
                  {report.tier1_pricing.confidence_interval_status}
                </span>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6 rounded-xl border border-slate-200 bg-slate-50 p-6 flex flex-col justify-between space-y-3">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Tier 3 • Adjusted Valuation & Repair Status
                </span>
                <span className="px-2.5 py-0.5 rounded-full bg-white border border-slate-300 text-[11px] font-semibold text-slate-800">
                  {report.tier3_repair_estimate.status}
                </span>
              </div>

              {hasValidAdjustedRange ? (
                <div className="text-2xl font-bold text-slate-900 pt-1">
                  {formatInr(report.indicative_valuation.min_adjusted_price_inr)} –{" "}
                  {formatInr(report.indicative_valuation.max_adjusted_price_inr)}
                </div>
              ) : (
                <div className="text-lg font-bold text-amber-900 pt-1">
                  Adjusted Valuation Not Applied
                </div>
              )}
            </div>

            <p className="text-xs text-slate-600 leading-relaxed">
              {report.indicative_valuation.rationale}
            </p>
          </div>
        </section>

        {report.tier1_pricing.is_out_of_vocabulary && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-4 flex items-start gap-2.5 text-xs text-amber-950">
            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">Out-of-Vocabulary Notice: </span>
              <span>
                {report.tier1_pricing.out_of_vocabulary_warning ??
                  "Vehicle brand or model was outside the training vocabulary."}
              </span>
            </div>
          </div>
        )}

        {/* Vehicle Details + Visual Inspection Thumbnails */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 border-t border-slate-200 pt-6">
          <div className="lg:col-span-6 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Verified Vehicle Specifications (`features_used`)
            </h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Brand / Model</div>
                <div className="font-semibold text-slate-900 mt-0.5">
                  {brand} {model}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Vehicle Age / Odometre</div>
                <div className="font-semibold text-slate-900 mt-0.5">
                  {String(vehicleAge ?? "—")} yrs ·{" "}
                  {typeof kmDriven === "number"
                    ? `${kmDriven.toLocaleString("en-IN")} km`
                    : String(kmDriven ?? "—")}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Fuel / Transmission</div>
                <div className="font-semibold text-slate-900 mt-0.5">
                  {String(fuelType ?? "—")} · {String(transmission ?? "—")}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Seller Classification</div>
                <div className="font-semibold text-slate-900 mt-0.5">
                  {String(sellerType ?? "—")}
                </div>
              </div>
              <div className="col-span-2 rounded-lg bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Optional Powertrain Specs</div>
                <div className="font-medium text-slate-800 mt-0.5">
                  Mileage: {features.mileage != null ? `${features.mileage} kmpl` : "Median imputed"} ·
                  Engine: {features.engine != null ? `${features.engine} CC` : "Median imputed"} ·
                  Power: {features.max_power != null ? `${features.max_power} bhp` : "Median imputed"} ·
                  Seats: {features.seats != null ? String(features.seats) : "Median imputed"}
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Confirmed Defects & Inspection Audit ({report.confirmed_defects.length})
            </h3>

            <div className="grid grid-cols-4 gap-2 text-center text-xs">
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
                <div className="text-[11px] text-slate-500">AI Raw</div>
                <div className="font-bold text-slate-900">{report.raw_detections_count}</div>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
                <div className="text-[11px] text-slate-500">AI Confirmed</div>
                <div className="font-bold text-slate-900">
                  {report.confirmed_yolo_defects_count}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
                <div className="text-[11px] text-slate-500">AI Rejected</div>
                <div className="font-bold text-slate-900">
                  {report.rejected_detections_count}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
                <div className="text-[11px] text-slate-500">Manual</div>
                <div className="font-bold text-slate-900">{report.manual_defects_count}</div>
              </div>
            </div>

            {report.confirmed_defects.length === 0 ? (
              <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-900 flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                <span>
                  {report.undamaged_confirmed
                    ? "Human appraiser explicitly confirmed zero physical defects present."
                    : "Zero confirmed defects recorded after human review."}
                </span>
              </div>
            ) : (
              <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
                {report.confirmed_defects.map((defect, idx) => (
                  <div
                    key={defect.defect_id ?? idx}
                    className="rounded-lg border border-slate-200 p-3 flex items-start justify-between gap-3 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-slate-900">
                        {formatDamageClassLabel(defect.damage_class)} ·{" "}
                        {formatViewLabel(defect.vehicle_view)}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        Source: <span className="font-mono">{defect.source}</span>
                        {defect.notes ? ` · ${defect.notes}` : ""}
                      </div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold shrink-0 ${getSeverityBadgeClasses(
                        defect.severity
                      )}`}
                    >
                      {formatSeverityLabel(defect.severity)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Session Photos Strip (if uploaded) */}
        {uploadedImages.length > 0 && (
          <section className="border-t border-slate-200 pt-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Submitted Inspection Photographs ({uploadedImages.length})
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {uploadedImages.map((img) => (
                <div
                  key={img.image_id}
                  className="border border-slate-200 rounded-lg overflow-hidden bg-slate-50"
                >
                  <img
                    src={resolveApiUrl(img.image_url)}
                    alt={formatViewLabel(img.vehicle_view)}
                    className="w-full h-28 object-cover"
                  />
                  <div className="px-2.5 py-1.5 text-[11px] font-medium text-slate-700 bg-white border-t border-slate-200">
                    {formatViewLabel(img.vehicle_view)}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Governance Audit Verification */}
        <section className="border-t border-slate-200 pt-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              <h3>Governance Custody & Invariant Audit</h3>
            </div>
            <span
              className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                report.governance_audit.governance_compliant
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-rose-50 text-rose-700 border-rose-200"
              }`}
            >
              {report.governance_audit.governance_compliant
                ? "Governance Compliant"
                : "Governance Violation"}
            </span>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {report.governance_audit.checks_passed.map((check) => (
              <span
                key={check}
                className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200 font-mono text-[11px] text-slate-700"
              >
                {check}
              </span>
            ))}
          </div>
          <p className="text-xs text-slate-600">
            <span className="font-semibold text-slate-800">Tier 3 Provenance Note: </span>
            {report.tier3_repair_estimate.provenance_note}
          </p>
        </section>

        {/* Unverified Reference Costs — Strictly Isolated Informational Section */}
        {unverifiedCosts && (
          <section className="rounded-xl border-2 border-amber-300 bg-amber-50/80 p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <div className="flex items-center gap-2 text-amber-950 font-bold text-sm">
                <Wrench className="h-4 w-4 text-amber-700 shrink-0" />
                <h3>{unverifiedCosts.title}</h3>
              </div>
              <span className="px-2.5 py-0.5 rounded-full bg-amber-200/80 border border-amber-400 text-[11px] font-mono font-semibold text-amber-950">
                UNVERIFIED_PLACEHOLDER · NOT APPLIED TO VALUATION
              </span>
            </div>

            <div className="flex items-start gap-2 text-xs text-amber-900 leading-relaxed">
              <Info className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
              <p>{unverifiedCosts.disclaimer}</p>
            </div>

            {unverifiedCosts.items.length > 0 && (
              <div className="overflow-x-auto rounded-lg border border-amber-200 bg-white">
                <table className="min-w-full text-left text-xs">
                  <thead className="bg-amber-100/70 text-amber-950">
                    <tr>
                      <th className="px-3 py-2 font-semibold">Defect</th>
                      <th className="px-3 py-2 font-semibold">Severity</th>
                      <th className="px-3 py-2 font-semibold">Repair Method</th>
                      <th className="px-3 py-2 font-semibold">Labor (Ref.)</th>
                      <th className="px-3 py-2 font-semibold">Parts (Ref.)</th>
                      <th className="px-3 py-2 font-semibold">Subtotal (Ref.)</th>
                      <th className="px-3 py-2 font-semibold">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-amber-100">
                    {unverifiedCosts.items.map((item) => (
                      <tr key={item.defect_id}>
                        <td className="px-3 py-2 font-medium text-slate-900">
                          {formatDamageClassLabel(item.damage_class)}
                        </td>
                        <td className="px-3 py-2 text-slate-700">
                          {formatSeverityLabel(item.severity)}
                        </td>
                        <td className="px-3 py-2 text-slate-700">{item.repair_method}</td>
                        <td className="px-3 py-2 text-slate-700">
                          {formatInr(item.labor_cost_min)} – {formatInr(item.labor_cost_max)}
                        </td>
                        <td className="px-3 py-2 text-slate-700">
                          {formatInr(item.parts_cost_min)} – {formatInr(item.parts_cost_max)}
                        </td>
                        <td className="px-3 py-2 font-semibold text-slate-900">
                          {formatInr(item.subtotal_min)} – {formatInr(item.subtotal_max)}
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] text-amber-800">
                          {item.verification_status}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {unverifiedCosts.missing_combinations.length > 0 && (
              <div className="text-xs text-amber-900">
                <span className="font-semibold">Unmapped combinations in catalog: </span>
                <span className="font-mono">
                  {unverifiedCosts.missing_combinations.join(", ")}
                </span>
              </div>
            )}
          </section>
        )}

        {/* Gemini Explanation or Deterministic Fallback */}
        <section className="border-t border-slate-200 pt-6 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 text-blue-600" />
              <h3>Appraisal Explanation Summary</h3>
            </div>

            <span
              className={`px-2.5 py-0.5 rounded-full border text-xs font-medium ${
                report.gemini_explanation.status === "GEMINI_LIVE"
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-slate-100 text-slate-700 border-slate-300"
              }`}
            >
              {report.gemini_explanation.status === "GEMINI_LIVE"
                ? `Gemini Live (${report.gemini_explanation.model_used ?? "configured"})`
                : "Deterministic Fallback Active"}
            </span>
          </div>

          {report.gemini_explanation.notice && (
            <div className="rounded-lg bg-slate-100 border border-slate-200 px-3.5 py-2 text-xs text-slate-700">
              <span className="font-semibold">Explanation Mode Notice: </span>
              {report.gemini_explanation.notice}
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5">
            <MarkdownNarrative content={report.gemini_explanation.narrative_markdown} />
          </div>
        </section>
      </article>
    </div>
  );
}
