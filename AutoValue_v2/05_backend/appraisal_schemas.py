"""Typed Pydantic v2 contracts for Phase 8 Tier 3 repair estimation and final appraisal."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

try:
    from .damage_schemas import CarDDDamageClass
    from .review_schemas import (
        AssessmentStateEnum,
        ConfirmedDefect,
        DefectSeverityEnum,
        DuplicateImageNotice,
        GovernanceAuditLog,
        HumanReviewStatusEnum,
    )
    from .schemas import PricingResponse
except ImportError:
    from damage_schemas import CarDDDamageClass
    from review_schemas import (
        AssessmentStateEnum,
        ConfirmedDefect,
        DefectSeverityEnum,
        DuplicateImageNotice,
        GovernanceAuditLog,
        HumanReviewStatusEnum,
    )
    from schemas import PricingResponse


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class AppraisalSchema(BaseModel):
    """Base immutable Phase 8 schema forbidding extra fields and non-finite floats."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )


class RepairEstimateStatusEnum(str, Enum):
    """Status values for strict-governance Tier 3 repair estimation."""

    NO_DEFECTS_CONFIRMED = "No defects confirmed"
    UNAVAILABLE = "Repair estimate unavailable"
    SKIPPED = "Skipped"


class GeminiExplanationStatusEnum(str, Enum):
    """Execution mode indicator for the optional Gemini explanation layer."""

    GEMINI_LIVE = "GEMINI_LIVE"
    FALLBACK_TEMPLATE = "FALLBACK_TEMPLATE"


class UnverifiedReferenceCostItem(AppraisalSchema):
    """Informational-only catalog line item carrying explicit unverified status."""

    defect_id: str = Field(min_length=1)
    damage_class: CarDDDamageClass
    severity: DefectSeverityEnum
    labor_cost_min: float = Field(ge=0)
    labor_cost_max: float = Field(ge=0)
    parts_cost_min: float = Field(ge=0)
    parts_cost_max: float = Field(ge=0)
    subtotal_min: float = Field(ge=0)
    subtotal_max: float = Field(ge=0)
    repair_method: str = Field(min_length=1)
    verification_status: Literal["UNVERIFIED_PLACEHOLDER"] = "UNVERIFIED_PLACEHOLDER"


class UnverifiedReferenceCostSummary(AppraisalSchema):
    """Non-applied informational breakdown for unverified placeholder catalog items."""

    title: Literal["Unverified Reference Costs — Informational Only"] = (
        "Unverified Reference Costs — Informational Only"
    )
    informational_only: Literal[True] = True
    applied_to_valuation: Literal[False] = False
    catalog_version: str = Field(min_length=1)
    catalog_verification_status: str = Field(min_length=1)
    items: tuple[UnverifiedReferenceCostItem, ...] = Field(default_factory=tuple)
    missing_combinations: tuple[str, ...] = Field(default_factory=tuple)
    disclaimer: str = Field(min_length=1)


class RepairEstimate(AppraisalSchema):
    """Tier 3 repair estimate enforcing strict Zero-Fabrication governance."""

    status: RepairEstimateStatusEnum
    total_repair_min: Optional[float] = Field(default=None, ge=0)
    total_repair_max: Optional[float] = Field(default=None, ge=0)
    currency: Literal["INR"] = "INR"
    provenance_note: str = Field(min_length=1)
    unverified_reference_costs: Optional[UnverifiedReferenceCostSummary] = None

    @model_validator(mode="after")
    def enforce_strict_zero_fabrication(self) -> "RepairEstimate":
        if self.status in (
            RepairEstimateStatusEnum.UNAVAILABLE,
            RepairEstimateStatusEnum.SKIPPED,
        ):
            if self.total_repair_min is not None or self.total_repair_max is not None:
                raise ValueError(
                    "Zero-Fabrication Mandate: totals must be None when repair estimate is "
                    f"'{self.status.value}'."
                )
        elif self.status is RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED:
            if self.total_repair_min != 0.0 or self.total_repair_max != 0.0:
                raise ValueError(
                    "NO_DEFECTS_CONFIRMED repair estimate must have zero min and max totals."
                )
        return self


class IndicativeValuationRange(AppraisalSchema):
    """Tier 3 valuation range preserving Tier 1 predicted_base_price invariance."""

    base_price_inr: float = Field(gt=0)
    min_adjusted_price_inr: Optional[float] = Field(default=None, ge=0)
    max_adjusted_price_inr: Optional[float] = Field(default=None, ge=0)
    repair_estimate_status: RepairEstimateStatusEnum
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_adjusted_bounds(self) -> "IndicativeValuationRange":
        if self.repair_estimate_status in (
            RepairEstimateStatusEnum.UNAVAILABLE,
            RepairEstimateStatusEnum.SKIPPED,
        ):
            if (
                self.min_adjusted_price_inr is not None
                or self.max_adjusted_price_inr is not None
            ):
                raise ValueError(
                    "Adjusted bounds must be None when repair estimate is unavailable or skipped."
                )
        elif self.repair_estimate_status is RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED:
            if (
                self.min_adjusted_price_inr != self.base_price_inr
                or self.max_adjusted_price_inr != self.base_price_inr
            ):
                raise ValueError(
                    "Undamaged confirmed bounds must equal base_price_inr."
                )
        return self


class GeminiExplanationResult(AppraisalSchema):
    """Read-only Tier 4 narrative result with explicit live/fallback status."""

    status: GeminiExplanationStatusEnum
    model_used: Optional[str] = None
    narrative_markdown: str = Field(min_length=1)
    notice: Optional[str] = None
    generated_at: datetime = Field(default_factory=_utc_now)


class FinalAppraisalReport(AppraisalSchema):
    """Complete governed 3-tier appraisal payload returned by AppraisalService."""

    appraisal_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    session_id: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=_utc_now)

    # Tier 1: Intact Market Valuation (Invariant)
    tier1_pricing: PricingResponse

    # Tier 2: Perception Log & Audited Human Review
    assessment_state: AssessmentStateEnum
    review_status: HumanReviewStatusEnum
    perception_available: bool
    raw_detections_count: int = Field(ge=0)
    pending_review_count: int = Field(ge=0)
    confirmed_yolo_defects_count: int = Field(ge=0)
    rejected_detections_count: int = Field(ge=0)
    manual_defects_count: int = Field(ge=0)
    confirmed_defects: tuple[ConfirmedDefect, ...] = Field(default_factory=tuple)
    duplicate_image_notices: tuple[DuplicateImageNotice, ...] = Field(
        default_factory=tuple
    )
    undamaged_confirmed: bool = False
    cardd_model_identifier: Optional[str] = None

    # Tier 3: Strict Zero-Fabrication Repair Estimation
    tier3_repair_estimate: RepairEstimate
    indicative_valuation: IndicativeValuationRange

    # Tier 4: Optional Read-Only Narrative
    gemini_explanation: GeminiExplanationResult

    # Cross-Tier Governance Proof
    governance_audit: GovernanceAuditLog
