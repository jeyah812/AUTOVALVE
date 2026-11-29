import { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CircleDot,
  Cpu,
  Eye,
  FileCheck2,
  Loader2,
  Plus,
  ShieldCheck,
  Trash2,
  UserCheck,
} from "lucide-react";
import { autoValueApi, resolveApiUrl } from "../../api/client";
import type {
  AppraisalSessionResponse,
  CarDDDamageClass,
  ConfirmedDefect,
  DamageDetection,
  DefectSeverity,
  FinalAppraisalReport,
  HumanReviewDecisionInput,
  HumanReviewResult,
  MetadataResponse,
  ReviewAction,
  VehicleView,
} from "../../api/types";
import {
  formatDamageClassLabel,
  formatInr,
  formatSeverityLabel,
  formatViewLabel,
  getAssessmentStateMeta,
  getReviewStatusMeta,
} from "../../utils/formatters";

interface DecisionDraft {
  action: ReviewAction;
  severity: DefectSeverity;
  modifiedDamageClass: CarDDDamageClass;
  auditReason: string;
}

interface PendingManualDefect {
  localId: string;
  damage_class: CarDDDamageClass;
  severity: DefectSeverity;
  vehicle_view: VehicleView;
  notes: string;
}

export interface ProcessingReviewStepProps {
  session: AppraisalSessionResponse;
  metadata: MetadataResponse;
  onReviewSubmitted: (result: HumanReviewResult) => void;
  onFinalized: (report: FinalAppraisalReport) => void;
  onOpenReport: () => void;
}

function buildInitialDrafts(session: AppraisalSessionResponse): Record<string, DecisionDraft> {
  const detections = session.detection_batch?.detections ?? [];
  const appliedMap = new Map(
    (session.latest_result?.decisions_applied ?? []).map((d) => [d.detection_id, d])
  );
  const drafts: Record<string, DecisionDraft> = {};
  for (const det of detections) {
    const existing = appliedMap.get(det.detection_id);
    drafts[det.detection_id] = {
      action: existing?.action ?? "CONFIRMED",
      severity: existing?.severity ?? "minor",
      modifiedDamageClass: existing?.modified_damage_class ?? det.damage_class,
      auditReason: existing?.audit_reason ?? "",
    };
  }
  return drafts;
}

export function ProcessingReviewStep({
  session,
  metadata,
  onReviewSubmitted,
  onFinalized,
  onOpenReport,
}: ProcessingReviewStepProps): JSX.Element {
  const detections: DamageDetection[] = session.detection_batch?.detections ?? [];
  const [drafts, setDrafts] = useState<Record<string, DecisionDraft>>(() =>
    buildInitialDrafts(session)
  );

  const [reviewerId, setReviewerId] = useState("appraiser_default");
  const [confirmUndamaged, setConfirmUndamaged] = useState(
    session.latest_result?.undamaged_confirmed ?? false
  );

  const [newManualClass, setNewManualClass] = useState<CarDDDamageClass>(
    metadata.damage_classes[0] ?? "dent"
  );
  const [newManualSeverity, setNewManualSeverity] = useState<DefectSeverity>(
    metadata.severities[0] ?? "minor"
  );
  const [newManualView, setNewManualView] = useState<VehicleView>(
    metadata.vehicle_views[0] ?? "front"
  );
  const [newManualNotes, setNewManualNotes] = useState("");
  const [queuedManualDefects, setQueuedManualDefects] = useState<PendingManualDefect[]>([]);

  const [submittingReview, setSubmittingReview] = useState(false);
  const [finalizing, setFinalizing] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  useEffect(() => {
    setDrafts(buildInitialDrafts(session));
    setConfirmUndamaged(session.latest_result?.undamaged_confirmed ?? false);
  }, [session.session_id, session.latest_result?.review_status]);

  const persistedManualDefects = (session.latest_result?.confirmed_defects ?? []).filter(
    (d) => d.source === "human_manual_entry"
  );

  const hasConfirmedOrModifiedAi = detections.some((det) => {
    const draft = drafts[det.detection_id];
    return draft && draft.action !== "REJECTED";
  });

  const hasAnyDefectIntent =
    hasConfirmedOrModifiedAi ||
    persistedManualDefects.length > 0 ||
    queuedManualDefects.length > 0;

  const isReviewCompleted = session.review_status === "REVIEW_COMPLETED";
  const stateMeta = getAssessmentStateMeta(session.assessment_state);
  const reviewMeta = getReviewStatusMeta(session.review_status);

  function updateDraft(detectionId: string, patch: Partial<DecisionDraft>) {
    setDrafts((prev) => ({
      ...prev,
      [detectionId]: {
        ...prev[detectionId],
        ...patch,
      },
    }));
  }

  function handleAddManualDefect() {
    setActionError(null);
    const created: PendingManualDefect = {
      localId: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      damage_class: newManualClass,
      severity: newManualSeverity,
      vehicle_view: newManualView,
      notes: newManualNotes.trim(),
    };
    setQueuedManualDefects((prev) => [...prev, created]);
    setConfirmUndamaged(false);
    setNewManualNotes("");
  }

  async function handleSubmitReview() {
    setActionError(null);
    setActionSuccess(null);

    const cleanedReviewer = reviewerId.trim();
    if (!cleanedReviewer) {
      setActionError("Reviewer ID cannot be empty.");
      return;
    }

    const decisionPayloads: HumanReviewDecisionInput[] = [];
    for (const det of detections) {
      const d = drafts[det.detection_id];
      if (!d) continue;
      if (d.action === "REJECTED" && !d.auditReason.trim()) {
        setActionError(
          `Rejected detection (${formatDamageClassLabel(det.damage_class)} in ${formatViewLabel(
            det.vehicle_view
          )}) requires an audit reason.`
        );
        return;
      }
      decisionPayloads.push({
        detection_id: det.detection_id,
        action: d.action,
        severity: d.action === "REJECTED" ? null : d.severity,
        modified_damage_class:
          d.action === "MODIFIED" ? d.modifiedDamageClass : null,
        audit_reason: d.auditReason.trim() || null,
        reviewer_id: cleanedReviewer,
      });
    }

    if (!hasAnyDefectIntent && !confirmUndamaged) {
      setActionError(
        "Either add/confirm at least one defect OR explicitly check 'Confirm Vehicle Undamaged' before submitting review."
      );
      return;
    }

    const manualPayloads: ConfirmedDefect[] = queuedManualDefects.map((item) => ({
      damage_class: item.damage_class,
      severity: item.severity,
      source: "human_manual_entry",
      vehicle_view: item.vehicle_view,
      confirmed_by: cleanedReviewer,
      notes: item.notes || null,
    }));

    setSubmittingReview(true);
    try {
      const result = await autoValueApi.submitReview(session.session_id, {
        decisions: decisionPayloads,
        manual_defects: manualPayloads,
        confirm_undamaged: hasAnyDefectIntent ? false : confirmUndamaged,
        reviewer_id: cleanedReviewer,
      });
      setQueuedManualDefects([]);
      onReviewSubmitted(result);
      setActionSuccess(
        `Human review saved (${result.review_status} · ${result.assessment_state}). You may now finalize the appraisal report.`
      );
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to submit human review."
      );
    } finally {
      setSubmittingReview(false);
    }
  }

  async function handleFinalize() {
    setActionError(null);
    setActionSuccess(null);
    setFinalizing(true);
    try {
      const report = await autoValueApi.finalizeAppraisal(session.session_id);
      onFinalized(report);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to finalize appraisal."
      );
    } finally {
      setFinalizing(false);
    }
  }

  const brand = String(session.tier1_pricing.features_used.brand ?? "Vehicle");
  const model = String(session.tier1_pricing.features_used.model ?? "");

  return (
    <div className="space-y-6">
      {/* Screen 6 Processing Timeline Card */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <div className="text-xs font-mono text-slate-500">
              Session ID: {session.session_id}
            </div>
            <h2 className="text-lg font-bold text-slate-900 mt-0.5">
              Vehicle Analysis & Human Custody Gate — {brand} {model}
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`px-2.5 py-1 rounded-full border text-xs font-medium ${stateMeta.classes}`}
            >
              {stateMeta.label}
            </span>
            <span
              className={`px-2.5 py-1 rounded-full border text-xs font-medium ${reviewMeta.classes}`}
            >
              {reviewMeta.label}
            </span>
          </div>
        </div>

        {/* Real 5-Stage Lifecycle Tracker (No fabricated percentages) */}
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
          <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3.5 space-y-1">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-900">
              <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
              <span>1. Specs Submitted</span>
            </div>
            <p className="text-[11px] text-emerald-800">
              {brand} {model} validated
            </p>
          </div>

          <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3.5 space-y-1">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-900">
              <Cpu className="h-4 w-4 text-emerald-600 shrink-0" />
              <span>2. Tier 1 Baseline</span>
            </div>
            <p className="text-[11px] font-semibold text-emerald-900">
              {formatInr(session.tier1_pricing.predicted_base_price)}
            </p>
          </div>

          <div
            className={`rounded-lg border p-3.5 space-y-1 ${
              session.perception_available
                ? "border-emerald-200 bg-emerald-50/70 text-emerald-900"
                : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <Eye className="h-4 w-4 shrink-0" />
              <span>3. Perception Stage</span>
            </div>
            <p className="text-[11px]">
              {!session.perception_available
                ? "Unavailable locally (manual review)"
                : session.uploaded_images.length === 0
                ? "Skipped (no images uploaded)"
                : `${detections.length} candidate detection(s)`}
            </p>
          </div>

          <div
            className={`rounded-lg border p-3.5 space-y-1 ${
              isReviewCompleted
                ? "border-emerald-200 bg-emerald-50/70 text-emerald-900"
                : "border-blue-200 bg-blue-50 text-blue-900"
            }`}
          >
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              {isReviewCompleted ? (
                <UserCheck className="h-4 w-4 text-emerald-600 shrink-0" />
              ) : (
                <CircleDot className="h-4 w-4 text-blue-600 shrink-0" />
              )}
              <span>4. Human Custody</span>
            </div>
            <p className="text-[11px]">{reviewMeta.label}</p>
          </div>

          <div
            className={`rounded-lg border p-3.5 space-y-1 ${
              session.final_report
                ? "border-emerald-200 bg-emerald-50/70 text-emerald-900"
                : "border-slate-200 bg-slate-50 text-slate-600"
            }`}
          >
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <FileCheck2 className="h-4 w-4 shrink-0" />
              <span>5. Finalize Report</span>
            </div>
            <p className="text-[11px]">
              {session.final_report ? "Completed" : "Requires Step 4"}
            </p>
          </div>
        </div>

        {/* OOV Notice if triggered by Tier 1 */}
        {session.tier1_pricing.is_out_of_vocabulary && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-950 flex items-start gap-2.5">
            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">Out-of-Vocabulary Notice: </span>
              <span>
                {session.tier1_pricing.out_of_vocabulary_warning ??
                  "Brand/model unseen in training vocabulary."}
              </span>
            </div>
          </div>
        )}

        {/* Duplicate Image Notices */}
        {session.duplicate_image_notices.length > 0 && (
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-950 space-y-1">
            <div className="font-semibold flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              <span>Duplicate Image Checksum Advisory</span>
            </div>
            {session.duplicate_image_notices.map((notice) => (
              <p key={notice.sha256_hash}>{notice.message}</p>
            ))}
          </div>
        )}
      </section>

      {/* Uploaded Session Images + SVG Detection Bounding Boxes */}
      {session.uploaded_images.length > 0 && (
        <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Uploaded Vehicle Photographs ({session.uploaded_images.length})
            </h3>
            <p className="text-xs text-slate-500">
              {session.perception_available
                ? "Candidate detections (if any) are overlaid in blue for human verification."
                : "CarDD perception weights are absent on this CPU runtime; visually inspect images below and record defects manually."}
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {session.uploaded_images.map((img) => {
              const imageDetections = detections.filter(
                (d) => d.image_id === img.image_id
              );
              return (
                <div
                  key={img.image_id}
                  className="border border-slate-200 rounded-lg overflow-hidden bg-slate-50"
                >
                  <div className="relative bg-slate-900">
                    <img
                      src={resolveApiUrl(img.image_url)}
                      alt={`${formatViewLabel(img.vehicle_view)} - ${img.file_name}`}
                      className="w-full h-48 object-contain"
                    />
                    {imageDetections.length > 0 && (
                      <svg
                        viewBox="0 0 1 1"
                        preserveAspectRatio="none"
                        className="absolute inset-0 w-full h-full pointer-events-none"
                      >
                        {imageDetections.map((det) => {
                          const [x1, y1, x2, y2] = det.bbox_xyxy;
                          return (
                            <rect
                              key={det.detection_id}
                              x={x1}
                              y={y1}
                              width={Math.max(0.01, x2 - x1)}
                              height={Math.max(0.01, y2 - y1)}
                              fill="rgba(37, 99, 235, 0.14)"
                              stroke="#3B82F6"
                              strokeWidth="0.012"
                            />
                          );
                        })}
                      </svg>
                    )}
                  </div>
                  <div className="p-3 bg-white border-t border-slate-200 text-xs flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {formatViewLabel(img.vehicle_view)}
                    </span>
                    <span className="text-slate-500 font-mono truncate">
                      {img.width}×{img.height}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Human-in-the-Loop Review Controls */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Human Defect Audit & Custody Submission
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              {detections.length > 0
                ? "Review every candidate detection below, optionally add manual defects, and submit to unlock finalization."
                : "Record any observed physical defects below or explicitly confirm that the vehicle is undamaged."}
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <label htmlFor="reviewer-id" className="font-medium text-slate-600">
              Reviewer ID:
            </label>
            <input
              id="reviewer-id"
              type="text"
              value={reviewerId}
              onChange={(e) => setReviewerId(e.target.value)}
              className="px-2.5 py-1.5 border border-slate-300 rounded-md text-xs font-mono text-slate-800 w-40"
            />
          </div>
        </div>

        {/* Candidate Detections Review Cards */}
        {detections.length > 0 && (
          <div className="space-y-3">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Candidate AI Detections ({detections.length})
            </h4>
            <div className="space-y-3">
              {detections.map((det) => {
                const draft = drafts[det.detection_id] ?? {
                  action: "CONFIRMED" as ReviewAction,
                  severity: "minor" as DefectSeverity,
                  modifiedDamageClass: det.damage_class,
                  auditReason: "",
                };
                return (
                  <div
                    key={det.detection_id}
                    className="border border-slate-200 rounded-xl p-4 bg-slate-50/70 space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">
                          {formatDamageClassLabel(det.damage_class)}
                        </span>
                        <span className="px-2 py-0.5 rounded bg-white border border-slate-200 text-[11px] font-medium text-slate-700">
                          {formatViewLabel(det.vehicle_view)}
                        </span>
                        <span className="text-[11px] font-mono text-slate-500">
                          Conf: {(det.confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                      <span className="text-[11px] font-mono text-slate-400">
                        ID: {det.detection_id.slice(0, 8)}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                      <div>
                        <label className="block text-[11px] font-medium text-slate-600 mb-1">
                          Disposition
                        </label>
                        <select
                          value={draft.action}
                          onChange={(e) =>
                            updateDraft(det.detection_id, {
                              action: e.target.value as ReviewAction,
                            })
                          }
                          className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
                        >
                          <option value="CONFIRMED">CONFIRMED</option>
                          <option value="MODIFIED">MODIFIED</option>
                          <option value="REJECTED">REJECTED</option>
                        </select>
                      </div>

                      {draft.action === "MODIFIED" && (
                        <div>
                          <label className="block text-[11px] font-medium text-slate-600 mb-1">
                            Corrected Class
                          </label>
                          <select
                            value={draft.modifiedDamageClass}
                            onChange={(e) =>
                              updateDraft(det.detection_id, {
                                modifiedDamageClass: e.target.value as CarDDDamageClass,
                              })
                            }
                            className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
                          >
                            {metadata.damage_classes.map((cls) => (
                              <option key={cls} value={cls}>
                                {formatDamageClassLabel(cls)}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      {draft.action !== "REJECTED" && (
                        <div>
                          <label className="block text-[11px] font-medium text-slate-600 mb-1">
                            Assigned Severity
                          </label>
                          <select
                            value={draft.severity}
                            onChange={(e) =>
                              updateDraft(det.detection_id, {
                                severity: e.target.value as DefectSeverity,
                              })
                            }
                            className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
                          >
                            {metadata.severities.map((sev) => (
                              <option key={sev} value={sev}>
                                {formatSeverityLabel(sev)}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className={draft.action === "CONFIRMED" ? "md:col-span-2" : ""}>
                        <label className="block text-[11px] font-medium text-slate-600 mb-1">
                          Audit Reason {draft.action === "REJECTED" ? "*" : "(Optional)"}
                        </label>
                        <input
                          type="text"
                          value={draft.auditReason}
                          onChange={(e) =>
                            updateDraft(det.detection_id, {
                              auditReason: e.target.value,
                            })
                          }
                          placeholder={
                            draft.action === "REJECTED"
                              ? "Required explanation for rejection"
                              : "Optional inspector notes"
                          }
                          className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Manual Defect Entry */}
        <div className="border-t border-slate-200 pt-5 space-y-4">
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Manual Defect Entry (`human_manual_entry`)
            </h4>
            <p className="text-xs text-slate-500 mt-0.5">
              Add physical defects observed during inspection (especially when CarDD perception is
              unavailable or missed subtle scratches/cracks).
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
            <div>
              <label htmlFor="manual-class" className="block text-[11px] font-medium text-slate-600 mb-1">
                Damage Class
              </label>
              <select
                id="manual-class"
                value={newManualClass}
                onChange={(e) => setNewManualClass(e.target.value as CarDDDamageClass)}
                className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                {metadata.damage_classes.map((cls) => (
                  <option key={cls} value={cls}>
                    {formatDamageClassLabel(cls)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="manual-severity" className="block text-[11px] font-medium text-slate-600 mb-1">
                Severity
              </label>
              <select
                id="manual-severity"
                value={newManualSeverity}
                onChange={(e) => setNewManualSeverity(e.target.value as DefectSeverity)}
                className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                {metadata.severities.map((sev) => (
                  <option key={sev} value={sev}>
                    {formatSeverityLabel(sev)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="manual-view" className="block text-[11px] font-medium text-slate-600 mb-1">
                Vehicle View
              </label>
              <select
                id="manual-view"
                value={newManualView}
                onChange={(e) => setNewManualView(e.target.value as VehicleView)}
                className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              >
                {metadata.vehicle_views.map((v) => (
                  <option key={v} value={v}>
                    {formatViewLabel(v)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="manual-notes" className="block text-[11px] font-medium text-slate-600 mb-1">
                Inspector Notes
              </label>
              <input
                id="manual-notes"
                type="text"
                value={newManualNotes}
                onChange={(e) => setNewManualNotes(e.target.value)}
                placeholder="e.g. Right rear bumper scuff"
                className="w-full px-2.5 py-2 text-xs border border-slate-300 rounded-lg bg-white"
              />
            </div>

            <button
              type="button"
              onClick={handleAddManualDefect}
              className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg border border-blue-300 bg-blue-50 text-blue-700 text-xs font-semibold hover:bg-blue-100 transition-colors"
            >
              <Plus className="h-4 w-4" />
              <span>Add Manual Defect</span>
            </button>
          </div>

          {(persistedManualDefects.length > 0 || queuedManualDefects.length > 0) && (
            <div className="space-y-2">
              {persistedManualDefects.map((defect, idx) => (
                <div
                  key={defect.defect_id ?? idx}
                  className="flex items-center justify-between rounded-lg bg-emerald-50 border border-emerald-200 px-3.5 py-2 text-xs"
                >
                  <div className="text-emerald-950">
                    <span className="font-semibold">
                      {formatDamageClassLabel(defect.damage_class)}
                    </span>{" "}
                    · {formatSeverityLabel(defect.severity)} ·{" "}
                    {formatViewLabel(defect.vehicle_view)}
                    {defect.notes ? ` — ${defect.notes}` : ""}
                  </div>
                  <span className="text-[11px] font-medium text-emerald-700">
                    Saved in server custody
                  </span>
                </div>
              ))}

              {queuedManualDefects.map((item) => (
                <div
                  key={item.localId}
                  className="flex items-center justify-between rounded-lg bg-slate-50 border border-slate-200 px-3.5 py-2 text-xs"
                >
                  <div className="text-slate-800">
                    <span className="font-semibold">
                      {formatDamageClassLabel(item.damage_class)}
                    </span>{" "}
                    · {formatSeverityLabel(item.severity)} ·{" "}
                    {formatViewLabel(item.vehicle_view)}
                    {item.notes ? ` — ${item.notes}` : ""}
                    <span className="ml-2 text-[11px] text-blue-600 font-medium">
                      (Queued to submit)
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setQueuedManualDefects((prev) =>
                        prev.filter((q) => q.localId !== item.localId)
                      )
                    }
                    className="p-1 text-slate-400 hover:text-rose-600"
                    aria-label="Remove queued manual defect"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Undamaged Confirmation */}
        <div className="border-t border-slate-200 pt-4">
          <label
            className={`flex items-start gap-3 rounded-lg border p-3.5 text-xs ${
              hasAnyDefectIntent
                ? "bg-slate-50 border-slate-200 text-slate-400 cursor-not-allowed"
                : "bg-slate-50 border-slate-300 text-slate-800 cursor-pointer hover:bg-blue-50/40"
            }`}
          >
            <input
              type="checkbox"
              disabled={hasAnyDefectIntent}
              checked={!hasAnyDefectIntent && confirmUndamaged}
              onChange={(e) => setConfirmUndamaged(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            <div>
              <div className="font-semibold">
                Confirm Vehicle Undamaged (`confirm_undamaged = true`)
              </div>
              <p className="text-[11px] mt-0.5 leading-relaxed">
                {hasAnyDefectIntent
                  ? "Disabled while confirmed or manual defects are present."
                  : "Required to complete human review custody when zero defects are confirmed."}
              </p>
            </div>
          </label>
        </div>

        {actionError && (
          <div
            role="alert"
            className="rounded-lg bg-rose-50 border border-rose-200 p-3.5 flex items-start gap-2.5 text-xs text-rose-900"
          >
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
            <span>{actionError}</span>
          </div>
        )}

        {actionSuccess && (
          <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3.5 flex items-start gap-2.5 text-xs text-emerald-900">
            <ShieldCheck className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
            <span>{actionSuccess}</span>
          </div>
        )}

        {/* Governance Submit + Finalize Controls */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pt-2 border-t border-slate-200">
          <button
            type="button"
            disabled={submittingReview || finalizing}
            onClick={handleSubmitReview}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800 disabled:opacity-50 transition-colors"
          >
            {submittingReview ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Submitting Review Custody…</span>
              </>
            ) : (
              <>
                <UserCheck className="h-4 w-4" />
                <span>
                  {isReviewCompleted ? "Update Human Review" : "1. Submit Human Review"}
                </span>
              </>
            )}
          </button>

          <div className="flex flex-wrap items-center gap-3">
            {session.final_report && (
              <button
                type="button"
                onClick={onOpenReport}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <span>View Existing Report</span>
              </button>
            )}

            <button
              type="button"
              disabled={!isReviewCompleted || finalizing || submittingReview}
              onClick={handleFinalize}
              title={
                isReviewCompleted
                  ? "Generate final governed appraisal report"
                  : "Submit completed human review first"
              }
              className="inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 disabled:opacity-50 transition-colors shadow-sm"
            >
              {finalizing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Finalizing Governed Appraisal…</span>
                </>
              ) : (
                <>
                  <span>2. Finalize Appraisal Report</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
