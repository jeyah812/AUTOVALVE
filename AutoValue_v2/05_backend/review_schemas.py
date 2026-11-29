"""Typed Pydantic v2 contracts for Phase 7B human damage review and governance."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

try:
    from .damage_schemas import (
        CarDDDamageClass,
        DamageDetection,
        DamageDetectionBatch,
        UploadedImage,
        VehicleView,
    )
    from .schemas import PricingResponse
except ImportError:
    from damage_schemas import (
        CarDDDamageClass,
        DamageDetection,
        DamageDetectionBatch,
        UploadedImage,
        VehicleView,
    )
    from schemas import PricingResponse


def _utc_now() -> datetime:
    """Returns a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def _ensure_utc_aware(value: datetime) -> datetime:
    """Ensures timestamps carry explicit timezone awareness (converting to UTC)."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (UTC).")
    return value.astimezone(timezone.utc)


class DefectSeverityEnum(str, Enum):
    """Severity classification assigned by human appraiser."""

    MINOR = "minor"
    MODERATE = "moderate"
    SEVERE = "severe"


class ReviewActionEnum(str, Enum):
    """Explicit disposition applied by a human appraiser to a candidate detection."""

    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"


class DefectSourceEnum(str, Enum):
    """Provenance source of a confirmed defect."""

    YOLO_CONFIRMED = "yolo_confirmed"
    HUMAN_MANUAL_ENTRY = "human_manual_entry"


class HumanReviewStatusEnum(str, Enum):
    """Lifecycle status of an appraiser review session."""

    PENDING_REVIEW = "PENDING_REVIEW"
    REVIEW_IN_PROGRESS = "REVIEW_IN_PROGRESS"
    REVIEW_COMPLETED = "REVIEW_COMPLETED"


class AssessmentStateEnum(str, Enum):
    """Six distinct perception and human review operational states."""

    NO_IMAGES_PROVIDED = "NO_IMAGES_PROVIDED"
    PERCEPTION_UNAVAILABLE = "PERCEPTION_UNAVAILABLE"
    ZERO_DETECTIONS_LOGGED = "ZERO_DETECTIONS_LOGGED"
    DEFECTS_AWAITING_REVIEW = "DEFECTS_AWAITING_REVIEW"
    DEFECTS_CONFIRMED = "DEFECTS_CONFIRMED"
    ALL_DEFECTS_REJECTED = "ALL_DEFECTS_REJECTED"


class ReviewSchema(BaseModel):
    """Base immutable schema rejecting extra fields and non-finite numbers."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )


class HumanReviewDecision(ReviewSchema):
    """Explicit appraiser action recorded for one candidate detection."""

    detection_id: str = Field(min_length=1)
    action: ReviewActionEnum
    severity: Optional[DefectSeverityEnum] = None
    modified_damage_class: Optional[CarDDDamageClass] = None
    audit_reason: Optional[str] = None
    reviewer_id: str = Field(default="appraiser_default", min_length=1)
    reviewed_at: datetime = Field(default_factory=_utc_now)

    @field_validator("detection_id", "reviewer_id")
    @classmethod
    def validate_non_blank_identifiers(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Identifier cannot be empty or whitespace.")
        return cleaned

    @field_validator("reviewed_at")
    @classmethod
    def validate_reviewed_at_utc(cls, value: datetime) -> datetime:
        return _ensure_utc_aware(value)

    @model_validator(mode="after")
    def validate_action_requirements(self) -> "HumanReviewDecision":
        cleaned_reason = (
            self.audit_reason.strip() if isinstance(self.audit_reason, str) else None
        )
        if self.action is ReviewActionEnum.REJECTED:
            if not cleaned_reason:
                raise ValueError(
                    "REJECTED decisions require a non-empty audit_reason."
                )
            if self.modified_damage_class is not None:
                raise ValueError(
                    "REJECTED decisions cannot specify modified_damage_class."
                )
        elif self.action is ReviewActionEnum.MODIFIED:
            if self.modified_damage_class is None and self.severity is None:
                raise ValueError(
                    "MODIFIED decisions must specify modified_damage_class and/or severity."
                )
        elif self.action is ReviewActionEnum.CONFIRMED:
            if self.modified_damage_class is not None:
                raise ValueError(
                    "CONFIRMED decisions cannot specify modified_damage_class; use MODIFIED."
                )
        object.__setattr__(self, "audit_reason", cleaned_reason)
        return self


class ConfirmedDefect(ReviewSchema):
    """Audited physical defect approved for downstream Tier 3 processing."""

    defect_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    damage_class: CarDDDamageClass
    severity: DefectSeverityEnum
    source: DefectSourceEnum
    detection_reference: Optional[str] = None
    image_id: Optional[str] = None
    vehicle_view: VehicleView = VehicleView.UNSPECIFIED
    confirmed_by: str = Field(default="certified_appraiser", min_length=1)
    confirmed_at: datetime = Field(default_factory=_utc_now)
    notes: Optional[str] = None

    @field_validator("defect_id", "confirmed_by")
    @classmethod
    def validate_non_blank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace.")
        return cleaned

    @field_validator("confirmed_at")
    @classmethod
    def validate_confirmed_at_utc(cls, value: datetime) -> datetime:
        return _ensure_utc_aware(value)

    @model_validator(mode="after")
    def validate_provenance(self) -> "ConfirmedDefect":
        if self.source is DefectSourceEnum.YOLO_CONFIRMED:
            if not self.detection_reference or not self.detection_reference.strip():
                raise ValueError(
                    "Confirmed defects from YOLO require detection_reference."
                )
        elif self.source is DefectSourceEnum.HUMAN_MANUAL_ENTRY:
            if self.detection_reference is not None:
                raise ValueError(
                    "Manual defects must not set detection_reference."
                )
        return self


class DuplicateImageNotice(ReviewSchema):
    """Non-destructive advisory notice when identical image bytes appear across views."""

    sha256_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    primary_image_id: str = Field(min_length=1)
    primary_vehicle_view: VehicleView
    duplicate_image_ids: tuple[str, ...] = Field(min_length=1)
    duplicate_vehicle_views: tuple[VehicleView, ...] = Field(min_length=1)
    message: str = Field(min_length=1)


class AuditHistoryEntry(ReviewSchema):
    """Immutable append-only audit log event recorded during review."""

    entry_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    timestamp: datetime = Field(default_factory=_utc_now)
    actor: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    details: str = Field(min_length=1)
    detection_id: Optional[str] = None

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp_utc(cls, value: datetime) -> datetime:
        return _ensure_utc_aware(value)


class PricingBaselineSnapshot(ReviewSchema):
    """
    Immutable pre-review snapshot of Tier 1 PricingResponse sealed with SHA-256.
    Captured before visual perception or human review begins so invariance can
    be cryptographically verified downstream.
    """

    baseline_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    captured_at: datetime = Field(default_factory=_utc_now)
    predicted_base_price: float = Field(gt=0)
    log_prediction: float
    currency: Literal["INR"] = "INR"
    model_identifier: str = Field(min_length=1)
    confidence_interval_status: Literal["PENDING_EMPIRICAL_CALIBRATION"] = (
        "PENDING_EMPIRICAL_CALIBRATION"
    )
    features_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("captured_at")
    @classmethod
    def validate_captured_at_utc(cls, value: datetime) -> datetime:
        return _ensure_utc_aware(value)


def compute_pricing_features_sha256(features_used: dict[str, Any]) -> str:
    """Compute canonical SHA-256 of PricingResponse.features_used (JSON-strict)."""
    canonical = json.dumps(
        features_used,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_pricing_response_sha256(pricing_response: PricingResponse) -> str:
    """Compute canonical SHA-256 over immutable Tier 1 pricing contract fields."""
    payload = {
        "predicted_base_price": pricing_response.predicted_base_price,
        "log_prediction": pricing_response.log_prediction,
        "currency": pricing_response.currency,
        "model_identifier": pricing_response.model_identifier,
        "prediction_status": pricing_response.prediction_status,
        "confidence_interval_lower_bound": pricing_response.confidence_interval_lower_bound,
        "confidence_interval_upper_bound": pricing_response.confidence_interval_upper_bound,
        "confidence_interval_status": pricing_response.confidence_interval_status,
        "features_used": pricing_response.features_used,
    }
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_pricing_log_consistency(
    predicted_base_price: float,
    log_prediction: float,
) -> tuple[bool, float]:
    """
    Verify predicted_base_price matches expm1(log_prediction) within the
    rounding tolerance implied by PricingService (2 INR decimals, 6 log decimals).

    Returns (is_consistent, allowed_tolerance_inr).
    """
    if (
        not isinstance(predicted_base_price, (int, float))
        or isinstance(predicted_base_price, bool)
        or not isinstance(log_prediction, (int, float))
        or isinstance(log_prediction, bool)
    ):
        return False, 0.0
    if not (math.isfinite(predicted_base_price) and math.isfinite(log_prediction)):
        return False, 0.0
    if predicted_base_price <= 0 or log_prediction <= 0 or log_prediction > 30.0:
        return False, 0.0

    expected_from_log = math.expm1(log_prediction)
    # 6-decimal rounding on log_prediction yields up to (price + 1) * 5e-7 error,
    # plus 2-decimal rounding on INR (0.005) and float headroom -> 1e-6 * (price + 1).
    allowed_tolerance = max(0.05, (predicted_base_price + 1.0) * 1e-6)
    return abs(expected_from_log - predicted_base_price) <= allowed_tolerance, allowed_tolerance


def capture_pricing_baseline(
    pricing_response: PricingResponse,
) -> PricingBaselineSnapshot:
    """
    Capture an immutable SHA-256-sealed pre-review baseline snapshot from Tier 1
    PricingResponse after validating log_prediction -> INR consistency.
    """
    if not isinstance(pricing_response, PricingResponse):
        raise ValueError("pricing_response must be a PricingResponse instance.")
    if pricing_response.prediction_status != "SUCCESS":
        raise ValueError("Cannot capture baseline from failed PricingResponse.")
    if (
        pricing_response.confidence_interval_lower_bound is not None
        or pricing_response.confidence_interval_upper_bound is not None
        or pricing_response.confidence_interval_status != "PENDING_EMPIRICAL_CALIBRATION"
    ):
        raise ValueError("PricingResponse violates confidence interval governance.")

    is_consistent, allowed_tol = verify_pricing_log_consistency(
        pricing_response.predicted_base_price,
        pricing_response.log_prediction,
    )
    if not is_consistent:
        raise ValueError(
            "PricingResponse log_prediction is inconsistent with predicted_base_price "
            f"(allowed tolerance ₹ {allowed_tol:.4f})."
        )

    return PricingBaselineSnapshot(
        predicted_base_price=pricing_response.predicted_base_price,
        log_prediction=pricing_response.log_prediction,
        currency=pricing_response.currency,
        model_identifier=pricing_response.model_identifier,
        confidence_interval_status=pricing_response.confidence_interval_status,
        features_sha256=compute_pricing_features_sha256(pricing_response.features_used),
        response_sha256=compute_pricing_response_sha256(pricing_response),
    )


class HumanReviewSession(ReviewSchema):
    """Immutable snapshot of an appraiser review session."""

    session_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
    perception_available: bool = True
    pricing_baseline: Optional[PricingBaselineSnapshot] = None
    detection_batch: Optional[DamageDetectionBatch] = None
    uploaded_images: tuple[UploadedImage, ...] = Field(default_factory=tuple)
    duplicate_image_notices: tuple[DuplicateImageNotice, ...] = Field(
        default_factory=tuple
    )
    review_status: HumanReviewStatusEnum
    assessment_state: AssessmentStateEnum
    pending_detection_ids: tuple[str, ...] = Field(default_factory=tuple)
    decisions_history: tuple[HumanReviewDecision, ...] = Field(default_factory=tuple)
    latest_decisions: tuple[HumanReviewDecision, ...] = Field(default_factory=tuple)
    confirmed_yolo_defects: tuple[ConfirmedDefect, ...] = Field(default_factory=tuple)
    manual_defects: tuple[ConfirmedDefect, ...] = Field(default_factory=tuple)
    rejected_detection_ids: tuple[str, ...] = Field(default_factory=tuple)
    undamaged_confirmed: bool = False
    undamaged_confirmed_by: Optional[str] = None
    undamaged_confirmed_at: Optional[datetime] = None
    audit_history: tuple[AuditHistoryEntry, ...] = Field(default_factory=tuple)

    @property
    def confirmed_defects(self) -> tuple[ConfirmedDefect, ...]:
        """Returns all audited defects (YOLO-confirmed/modified plus manual)."""
        return self.confirmed_yolo_defects + self.manual_defects


class HumanReviewResult(ReviewSchema):
    """Structured review output consumed by GovernanceService and downstream tiers."""

    session_id: str = Field(min_length=1)
    review_status: HumanReviewStatusEnum
    assessment_state: AssessmentStateEnum
    perception_available: bool
    pricing_baseline: Optional[PricingBaselineSnapshot] = None
    raw_detections_count: int = Field(ge=0)
    pending_review_count: int = Field(ge=0)
    pending_detection_ids: tuple[str, ...] = Field(default_factory=tuple)
    confirmed_yolo_defects_count: int = Field(ge=0)
    rejected_detections_count: int = Field(ge=0)
    manual_defects_count: int = Field(ge=0)
    confirmed_defects: tuple[ConfirmedDefect, ...] = Field(default_factory=tuple)
    decisions_applied: tuple[HumanReviewDecision, ...] = Field(default_factory=tuple)
    duplicate_image_notices: tuple[DuplicateImageNotice, ...] = Field(
        default_factory=tuple
    )
    undamaged_confirmed: bool = False
    undamaged_confirmed_by: Optional[str] = None
    undamaged_confirmed_at: Optional[datetime] = None
    audit_history: tuple[AuditHistoryEntry, ...] = Field(default_factory=tuple)


class GovernanceAuditLog(ReviewSchema):
    """Immutable cross-tier governance audit output emitted by GovernanceService."""

    audit_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    session_id: str = Field(min_length=1)
    audited_at: datetime = Field(default_factory=_utc_now)
    review_status: HumanReviewStatusEnum
    assessment_state: AssessmentStateEnum
    governance_compliant: bool
    ready_for_downstream_appraisal: bool
    base_price_inr: float = Field(gt=0)
    base_price_invariant_verified: bool
    pending_review_count: int = Field(ge=0)
    confirmed_defects_count: int = Field(ge=0)
    checks_passed: tuple[str, ...] = Field(default_factory=tuple)
    violations: tuple[str, ...] = Field(default_factory=tuple)
    audit_entries: tuple[str, ...] = Field(default_factory=tuple)
