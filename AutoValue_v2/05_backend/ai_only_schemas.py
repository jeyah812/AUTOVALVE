"""Isolated Pydantic v2 contracts for the AI_ONLY_DEMO appraisal workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

try:
    from .damage_schemas import CarDDDamageClass, DamageDetectionBatch, VehicleView
    from .review_schemas import DuplicateImageNotice
    from .schemas import PricingResponse
except ImportError:
    from damage_schemas import CarDDDamageClass, DamageDetectionBatch, VehicleView
    from review_schemas import DuplicateImageNotice
    from schemas import PricingResponse


AI_ONLY_WORKFLOW_MODE = "AI_ONLY_DEMO"
PROVISIONAL_VALUATION_STATUS = "AI_ESTIMATED_PROVISIONAL"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AiSeverityEnum(str, Enum):
    """Gemini-assessed visible defect severity."""

    MINOR = "minor"
    MODERATE = "moderate"
    SEVERE = "severe"


class AiGeminiCallStatus(str, Enum):
    """Explicit execution status distinguishing live Gemini output from fallback."""

    GEMINI_LIVE = "GEMINI_LIVE"
    FALLBACK_DETERMINISTIC = "FALLBACK_DETERMINISTIC"


class AiOnlySchema(BaseModel):
    """Strict immutable base model rejecting unknown fields and non-finite numbers."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )


class AiDamageAssessmentItem(AiOnlySchema):
    """Validated AI-assessed defect severity, repair range, deduction, and provenance."""

    damage_id: str = Field(min_length=1)
    damage_category: CarDDDamageClass
    estimated_severity: AiSeverityEnum
    visual_observations: str = Field(min_length=1)
    estimated_repair_cost_min: float = Field(ge=0.0)
    estimated_repair_cost_max: float = Field(ge=0.0)
    suggested_deduction: float = Field(ge=0.0)
    uncertainty: str = Field(min_length=1)
    explanation: str = Field(min_length=1)

    # Overlap & deduction audit metadata (populated by ai_only_valuation)
    assessment_source: Literal["gemini_live", "heuristic_fallback"] = "gemini_live"
    is_duplicate: bool = False
    duplicate_of_damage_id: Optional[str] = None
    deduction_counted: bool = True
    applied_deduction: float = Field(default=0.0, ge=0.0)

    # Raw YOLO candidate provenance (never mutating raw YOLO records)
    source_image_id: Optional[str] = None
    source_vehicle_view: VehicleView = VehicleView.UNSPECIFIED
    yolo_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    bbox_xyxy: Optional[tuple[float, float, float, float]] = None

    @model_validator(mode="after")
    def validate_cost_bounds(self) -> "AiDamageAssessmentItem":
        if self.estimated_repair_cost_max < self.estimated_repair_cost_min:
            raise ValueError(
                "estimated_repair_cost_max must be greater than or equal to "
                "estimated_repair_cost_min."
            )
        return self


class AiDamageAssessmentBatch(AiOnlySchema):
    """Structured multimodal Gemini damage assessment result or honest fallback."""

    status: AiGeminiCallStatus
    requested_model: str = Field(min_length=1)
    model_used: Optional[str] = None
    assessments: tuple[AiDamageAssessmentItem, ...] = Field(default_factory=tuple)
    raw_response_excerpt: Optional[str] = None
    parsed_valid: bool = True
    validation_warnings: tuple[str, ...] = Field(default_factory=tuple)
    notice: Optional[str] = None
    generated_at: datetime = Field(default_factory=_utc_now)


class AiNarrativeBlock(AiOnlySchema):
    """Gemini preliminary or final appraisal narrative with transparent fallback notice."""

    status: AiGeminiCallStatus
    requested_model: str = Field(min_length=1)
    model_used: Optional[str] = None
    markdown: str = Field(min_length=1)
    notice: Optional[str] = None
    raw_response_excerpt: Optional[str] = None
    generated_at: datetime = Field(default_factory=_utc_now)


class AiProvisionalValuation(AiOnlySchema):
    """Automatic AI-only provisional adjusted valuation isolated from workshop catalog."""

    status: Literal["AI_ESTIMATED_PROVISIONAL"] = PROVISIONAL_VALUATION_STATUS
    currency: Literal["INR"] = "INR"
    predicted_base_price_inr: float = Field(gt=0.0)
    total_ai_estimated_deduction_inr: float = Field(ge=0.0)
    provisional_adjusted_value_inr: float = Field(ge=0.0)
    total_repair_cost_min_inr: float = Field(ge=0.0)
    total_repair_cost_max_inr: float = Field(ge=0.0)
    deduction_count_applied: int = Field(ge=0)
    duplicate_suppressed_count: int = Field(ge=0)
    excessive_deduction_capped: bool = False
    deduction_basis: Literal["none", "gemini_live", "heuristic_fallback", "mixed"] = "none"
    has_fallback_heuristic_estimates: bool = False
    validation_notes: tuple[str, ...] = Field(default_factory=tuple)
    workshop_catalog_status: Literal["SEPARATE_UNVERIFIED_CATALOG_NOT_USED"] = (
        "SEPARATE_UNVERIFIED_CATALOG_NOT_USED"
    )
    disclaimer: str = Field(min_length=1)


class AiUploadedImageSummary(AiOnlySchema):
    """Metadata and image endpoint URI for an uploaded demo session photo."""

    image_id: str = Field(min_length=1)
    file_name: str = Field(min_length=1)
    mime_type: str = Field(min_length=1)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    vehicle_view: VehicleView
    sha256_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    image_url: str = Field(min_length=1)


class AiOnlyAppraisalReport(AiOnlySchema):
    """Complete isolated AI_ONLY_DEMO report distinguishing all valuation tiers."""

    appraisal_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    session_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    workflow_mode: Literal["AI_ONLY_DEMO"] = AI_ONLY_WORKFLOW_MODE
    created_at: datetime = Field(default_factory=_utc_now)

    # 1. Original CatBoost predicted price (strictly immutable)
    tier1_pricing: PricingResponse

    # 2. Raw YOLO perception outputs (untouched by Gemini)
    perception_available: bool
    cardd_model_identifier: Optional[str] = None
    detection_batch: Optional[DamageDetectionBatch] = None
    uploaded_images: tuple[AiUploadedImageSummary, ...] = Field(default_factory=tuple)
    duplicate_image_notices: tuple[DuplicateImageNotice, ...] = Field(
        default_factory=tuple
    )

    # 3. Preliminary AI damage narrative
    preliminary_explanation: AiNarrativeBlock

    # 4. Structured Gemini damage assessment (severity + repair range + deduction)
    damage_assessment: AiDamageAssessmentBatch

    # 5. Automatic AI-estimated provisional adjusted valuation
    provisional_valuation: AiProvisionalValuation

    # 6. Final Gemini appraisal explanation
    final_explanation: AiNarrativeBlock

    # Mode boundaries
    human_review_required: Literal[False] = False
    legacy_governance_untouched: Literal[True] = True

    def model_summary_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "workflow_mode": self.workflow_mode,
            "base_price_inr": self.tier1_pricing.predicted_base_price,
            "total_deduction_inr": self.provisional_valuation.total_ai_estimated_deduction_inr,
            "provisional_adjusted_value_inr": self.provisional_valuation.provisional_adjusted_value_inr,
            "valuation_status": self.provisional_valuation.status,
            "assessment_status": self.damage_assessment.status.value,
        }
