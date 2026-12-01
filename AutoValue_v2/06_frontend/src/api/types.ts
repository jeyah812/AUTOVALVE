export type CarDDDamageClass =
  | "dent"
  | "scratch"
  | "crack"
  | "glass_shatter"
  | "lamp_broken"
  | "tire_flat";

export type DefectSeverity = "minor" | "moderate" | "severe";

export type VehicleView =
  | "front"
  | "rear"
  | "side_left"
  | "side_right"
  | "engine_bay"
  | "interior"
  | "unspecified";

export type ReviewAction = "CONFIRMED" | "REJECTED" | "MODIFIED";

export type DefectSource = "yolo_confirmed" | "human_manual_entry";

export type HumanReviewStatus =
  | "PENDING_REVIEW"
  | "REVIEW_IN_PROGRESS"
  | "REVIEW_COMPLETED";

export type AssessmentState =
  | "NO_IMAGES_PROVIDED"
  | "PERCEPTION_UNAVAILABLE"
  | "ZERO_DETECTIONS_LOGGED"
  | "DEFECTS_AWAITING_REVIEW"
  | "DEFECTS_CONFIRMED"
  | "ALL_DEFECTS_REJECTED";

export type DetectionRunStatus =
  | "NO_IMAGES_PROVIDED"
  | "ZERO_DETECTIONS_LOGGED"
  | "CANDIDATE_DEFECTS_DETECTED";

export type RepairEstimateStatus =
  | "No defects confirmed"
  | "Repair estimate unavailable"
  | "Skipped";

export type GeminiExplanationStatus = "GEMINI_LIVE" | "FALLBACK_TEMPLATE";

export interface HealthResponse {
  status: string;
  catboost_loaded: boolean;
  catboost_model_identifier: string;
  catboost_sha256: string;
  perception_configured: boolean;
  cardd_model_identifier: string | null;
  cardd_expected_sha256: string;
  gemini_configured: boolean;
  gemini_model_id?: string;
  ai_only_demo_supported?: boolean;
  repair_catalog_verification_status: string;
}

export interface VehicleSpecificationInput {
  brand: string;
  model: string;
  vehicle_age: number;
  km_driven: number;
  seller_type: "Dealer" | "Individual" | "Trustmark Dealer";
  fuel_type: "Diesel" | "Petrol" | "CNG" | "LPG" | "Electric";
  transmission_type: "Manual" | "Automatic";
  mileage?: number | null;
  engine?: number | null;
  max_power?: number | null;
  seats?: number | null;
}

export interface VehiclePreset {
  label: string;
  spec: VehicleSpecificationInput;
}

export interface MetadataResponse {
  trained_brands: string[];
  trained_models: string[];
  seller_types: Array<"Dealer" | "Individual" | "Trustmark Dealer">;
  fuel_types: Array<"Diesel" | "Petrol" | "CNG" | "LPG" | "Electric">;
  transmission_types: Array<"Manual" | "Automatic">;
  damage_classes: CarDDDamageClass[];
  severities: DefectSeverity[];
  vehicle_views: VehicleView[];
  feature_bounds: Record<
    string,
    { min: number; max: number; optional?: boolean }
  >;
  presets: VehiclePreset[];
}

export interface PricingResponse {
  predicted_base_price: number;
  currency: "INR";
  model_identifier: string;
  prediction_status: "SUCCESS" | "FAILED";
  confidence_interval_lower_bound: number | null;
  confidence_interval_upper_bound: number | null;
  confidence_interval_status: "PENDING_EMPIRICAL_CALIBRATION";
  is_out_of_vocabulary: boolean;
  out_of_vocabulary_warning: string | null;
  features_used: Record<string, string | number | null>;
  inference_time_ms: number;
  log_prediction: number;
}

export interface UploadedImageSummary {
  image_id: string;
  file_name: string;
  mime_type: string;
  width: number;
  height: number;
  vehicle_view: VehicleView;
  sha256_hash: string;
  image_url: string;
}

export interface DuplicateImageNotice {
  sha256_hash: string;
  primary_image_id: string;
  primary_vehicle_view: VehicleView;
  duplicate_image_ids: string[];
  duplicate_vehicle_views: VehicleView[];
  message: string;
}

export interface DamageDetection {
  detection_id: string;
  image_id: string;
  image_reference: string;
  vehicle_view: VehicleView;
  damage_class: CarDDDamageClass;
  confidence: number;
  bbox_xyxy: [number, number, number, number];
  model_identifier: string;
  detected_at: string;
  review_status: "PENDING_REVIEW";
}

export interface ImageInferenceSummary {
  image_id: string;
  image_reference: string;
  vehicle_view: VehicleView;
  model_identifier: string;
  inference_time_ms: number;
  detection_count: number;
}

export interface DamageDetectionBatch {
  status: DetectionRunStatus;
  image_results: ImageInferenceSummary[];
  detections: DamageDetection[];
  interpretation_note: string;
}

export interface HumanReviewDecisionInput {
  detection_id: string;
  action: ReviewAction;
  severity?: DefectSeverity | null;
  modified_damage_class?: CarDDDamageClass | null;
  audit_reason?: string | null;
  reviewer_id?: string;
}

export interface ConfirmedDefect {
  defect_id?: string;
  damage_class: CarDDDamageClass;
  severity: DefectSeverity;
  source: DefectSource;
  detection_reference?: string | null;
  image_id?: string | null;
  vehicle_view: VehicleView;
  confirmed_by?: string;
  confirmed_at?: string;
  notes?: string | null;
}

export interface AuditHistoryEntry {
  entry_id: string;
  timestamp: string;
  actor: string;
  event_type: string;
  details: string;
  detection_id: string | null;
}

export interface PricingBaselineSnapshot {
  baseline_id: string;
  captured_at: string;
  predicted_base_price: number;
  log_prediction: number;
  currency: "INR";
  model_identifier: string;
  confidence_interval_status: "PENDING_EMPIRICAL_CALIBRATION";
  features_sha256: string;
  response_sha256: string;
}

export interface HumanReviewResult {
  session_id: string;
  review_status: HumanReviewStatus;
  assessment_state: AssessmentState;
  perception_available: boolean;
  pricing_baseline: PricingBaselineSnapshot | null;
  raw_detections_count: number;
  pending_review_count: number;
  pending_detection_ids: string[];
  confirmed_yolo_defects_count: number;
  rejected_detections_count: number;
  manual_defects_count: number;
  confirmed_defects: ConfirmedDefect[];
  decisions_applied: Array<HumanReviewDecisionInput & { reviewed_at: string }>;
  duplicate_image_notices: DuplicateImageNotice[];
  undamaged_confirmed: boolean;
  undamaged_confirmed_by: string | null;
  undamaged_confirmed_at: string | null;
  audit_history: AuditHistoryEntry[];
}

export interface UnverifiedReferenceCostItem {
  defect_id: string;
  damage_class: CarDDDamageClass;
  severity: DefectSeverity;
  labor_cost_min: number;
  labor_cost_max: number;
  parts_cost_min: number;
  parts_cost_max: number;
  subtotal_min: number;
  subtotal_max: number;
  repair_method: string;
  verification_status: "UNVERIFIED_PLACEHOLDER";
}

export interface UnverifiedReferenceCostSummary {
  title: "Unverified Reference Costs — Informational Only";
  informational_only: true;
  applied_to_valuation: false;
  catalog_version: string;
  catalog_verification_status: string;
  items: UnverifiedReferenceCostItem[];
  missing_combinations: string[];
  disclaimer: string;
}

export interface RepairEstimate {
  status: RepairEstimateStatus;
  total_repair_min: number | null;
  total_repair_max: number | null;
  currency: "INR";
  provenance_note: string;
  unverified_reference_costs: UnverifiedReferenceCostSummary | null;
}

export interface IndicativeValuationRange {
  base_price_inr: number;
  min_adjusted_price_inr: number | null;
  max_adjusted_price_inr: number | null;
  repair_estimate_status: RepairEstimateStatus;
  rationale: string;
}

export interface GeminiExplanationResult {
  status: GeminiExplanationStatus;
  model_used: string | null;
  narrative_markdown: string;
  notice: string | null;
  generated_at: string;
}

export interface GovernanceAuditLog {
  audit_id: string;
  session_id: string;
  audited_at: string;
  review_status: HumanReviewStatus;
  assessment_state: AssessmentState;
  governance_compliant: boolean;
  ready_for_downstream_appraisal: boolean;
  base_price_inr: number;
  base_price_invariant_verified: boolean;
  pending_review_count: number;
  confirmed_defects_count: number;
  checks_passed: string[];
  violations: string[];
  audit_entries: string[];
}

export interface FinalAppraisalReport {
  appraisal_id: string;
  session_id: string;
  created_at: string;
  tier1_pricing: PricingResponse;
  assessment_state: AssessmentState;
  review_status: HumanReviewStatus;
  perception_available: boolean;
  raw_detections_count: number;
  pending_review_count: number;
  confirmed_yolo_defects_count: number;
  rejected_detections_count: number;
  manual_defects_count: number;
  confirmed_defects: ConfirmedDefect[];
  duplicate_image_notices: DuplicateImageNotice[];
  undamaged_confirmed: boolean;
  cardd_model_identifier: string | null;
  tier3_repair_estimate: RepairEstimate;
  indicative_valuation: IndicativeValuationRange;
  gemini_explanation: GeminiExplanationResult;
  governance_audit: GovernanceAuditLog;
}

export interface AppraisalSessionResponse {
  session_id: string;
  created_at: string;
  updated_at: string;
  review_status: HumanReviewStatus;
  assessment_state: AssessmentState;
  perception_available: boolean;
  cardd_model_identifier: string | null;
  tier1_pricing: PricingResponse;
  uploaded_images: UploadedImageSummary[];
  duplicate_image_notices: DuplicateImageNotice[];
  detection_batch: DamageDetectionBatch | null;
  pending_detection_ids: string[];
  latest_result: HumanReviewResult | null;
  final_report: FinalAppraisalReport | null;
}

export interface ReviewSubmissionRequest {
  decisions?: HumanReviewDecisionInput[];
  manual_defects?: ConfirmedDefect[];
  confirm_undamaged?: boolean;
  reviewer_id?: string;
}

export interface ModelLabEvidenceResponse {
  datasets: {
    cardekho: {
      raw_rows: number;
      cleaned_rows: number;
      modeling_rows: number;
      train_rows: number;
      test_rows: number;
      split: string;
      target_transform: string;
      duplicate_twin_overlap: { count: number; mae_delta_inr: number };
    };
    cardd: {
      total_images: number;
      total_annotations: number;
      heldout_test_split: string;
      classes: CarDDDamageClass[];
    };
    dvm_car: {
      ads: number;
      images: number;
      pricing_status: string;
    };
  };
  pricing_leaderboard: Array<{
    model: string;
    mae_inr: number;
    rmse_inr: number;
    r2: number;
    status: string;
  }>;
  exp2_hybrid_exclusion: { note: string };
  yolo_validation: {
    authentic_sha256: string;
    rejected_local_coco_sha256: string;
    val_810_metrics: {
      precision: number;
      recall: number;
      map50: number;
      map50_95: number;
    };
    test_374_metrics: {
      precision: number;
      recall: number;
      map50: number;
      map50_95: number;
    };
    colab_t4_20_image_sample: {
      images: number;
      detections: number;
      tp: number;
      fp: number;
      fn: number;
      precision: number;
      recall: number;
      f1: number;
      mean_wall_clock_call_ms: number;
      weak_classes: { scratch_recall: number; crack_recall: number };
      scope_note: string;
    };
    example_images: Array<{ file_name: string; url: string }>;
  };
  repair_catalog_status: {
    version: string;
    populated_combinations: number;
    total_combinations: number;
    missing_combinations: string[];
    verification_status: string;
    governance_policy: string;
  };
  catboost_sample_tests: Array<Record<string, string>>;
}

export type AiGeminiCallStatus = "GEMINI_LIVE" | "FALLBACK_DETERMINISTIC";

export type AiAssessmentSource = "gemini_live" | "heuristic_fallback";

export type AiDeductionBasis =
  | "none"
  | "gemini_live"
  | "heuristic_fallback"
  | "mixed";

export interface AiDamageAssessmentItem {
  damage_id: string;
  damage_category: CarDDDamageClass;
  estimated_severity: DefectSeverity;
  visual_observations: string;
  estimated_repair_cost_min: number;
  estimated_repair_cost_max: number;
  suggested_deduction: number;
  uncertainty: string;
  explanation: string;
  assessment_source?: AiAssessmentSource | string;
  is_duplicate: boolean;
  duplicate_of_damage_id: string | null;
  deduction_counted: boolean;
  applied_deduction: number;
  source_image_id: string | null;
  source_vehicle_view: VehicleView;
  yolo_confidence: number | null;
  bbox_xyxy: [number, number, number, number] | null;
}

export interface AiDamageAssessmentBatch {
  status: AiGeminiCallStatus;
  requested_model: string;
  model_used: string | null;
  assessments: AiDamageAssessmentItem[];
  raw_response_excerpt: string | null;
  parsed_valid: boolean;
  validation_warnings: string[];
  notice: string | null;
  generated_at: string;
}

export interface AiNarrativeBlock {
  status: AiGeminiCallStatus;
  requested_model: string;
  model_used: string | null;
  markdown: string;
  notice: string | null;
  raw_response_excerpt: string | null;
  generated_at: string;
}

export interface AiProvisionalValuation {
  status: "AI_ESTIMATED_PROVISIONAL";
  currency: "INR";
  predicted_base_price_inr: number;
  total_ai_estimated_deduction_inr: number;
  provisional_adjusted_value_inr: number;
  total_repair_cost_min_inr: number;
  total_repair_cost_max_inr: number;
  deduction_count_applied: number;
  duplicate_suppressed_count: number;
  excessive_deduction_capped: boolean;
  deduction_basis?: AiDeductionBasis | string;
  has_fallback_heuristic_estimates?: boolean;
  validation_notes: string[];
  workshop_catalog_status: "SEPARATE_UNVERIFIED_CATALOG_NOT_USED";
  disclaimer: string;
}

export interface AiOnlyAppraisalReport {
  appraisal_id: string;
  session_id: string;
  workflow_mode: "AI_ONLY_DEMO";
  created_at: string;
  tier1_pricing: PricingResponse;
  perception_available: boolean;
  cardd_model_identifier: string | null;
  detection_batch: DamageDetectionBatch | null;
  uploaded_images: UploadedImageSummary[];
  duplicate_image_notices: DuplicateImageNotice[];
  preliminary_explanation: AiNarrativeBlock;
  damage_assessment: AiDamageAssessmentBatch;
  provisional_valuation: AiProvisionalValuation;
  final_explanation: AiNarrativeBlock;
  human_review_required: false;
  legacy_governance_untouched: true;
}
