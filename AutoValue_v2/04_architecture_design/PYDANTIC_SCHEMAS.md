# AutoValue v2 — Domain Schema Specifications (Pydantic v2)

This document contains the corrected, production-ready Pydantic v2 schema specifications for the AutoValue v2 modular monolithic Python application. These schemas enforce strict data contracts across internal service modules, align input validation with the trained CatBoost pipeline, handle optional specifications consistently, and enforce zero-fabrication governance.

---

## 1. Core Architectural Corrections & Invariants (Phase 4.1)

1. **Modular Monolithic Architecture:**
   AutoValue v2 is structured as a **modular monolithic Python package** (`autovalue`), not as independently deployed network microservices. Services are decoupled Python classes operating within a single unified process runtime.
2. **Preservation of the 11 CatBoost Training Features & Column Order:**
   The trained pipeline artifact (`models/catboost_price_model.pkl`) enforces `feature_names_in_`:
   `['brand', 'model', 'vehicle_age', 'km_driven', 'seller_type', 'fuel_type', 'transmission_type', 'mileage', 'engine', 'max_power', 'seats']`.
   The schema and conversion methods preserve this exact naming and column order.
3. **Pydantic Input Consistency & Numerical Imputation:**
   To resolve the contradiction between strict field requirements and median imputation:
   - Primary operational specifications (`brand`, `model`, `vehicle_age`, `km_driven`, `seller_type`, `fuel_type`, `transmission_type`) are mandatory.
   - Secondary technical powertrain attributes (`mileage`, `engine`, `max_power`, `seats`) are typed as `Optional[float] = None`.
   - When provided, they are validated against empirical CarDekho physical bounds.
   - When omitted or passed as `None`, `to_catboost_df()` passes `np.nan`. The trained pipeline's internal `preprocessor` natively applies `SimpleImputer(strategy='median')` fitted during original training.
4. **Confidence Interval Status (Pending Empirical Calibration):**
   The reported CatBoost holdout metric ($RMSE = ₹ 164,129.73$) was calculated in **INR space**, not log space. Using INR RMSE directly in an additive log interval ($\pm 1.645 \times RMSE$) is mathematically invalid. Because no calibrated confidence interval formula was established in the original research, confidence bounds are marked `lower_bound_inr: Optional[float] = None`, `upper_bound_inr: Optional[float] = None`, and `confidence_interval_status: str = "PENDING_EMPIRICAL_CALIBRATION"`.
5. **YOLO Perception & Human Review States:**
   - **Zero detections is NOT proof of an undamaged vehicle.** The model returning zero candidate bounding boxes simply indicates `ZERO_DETECTIONS_LOGGED`. The vehicle cannot be certified undamaged without appraiser confirmation.
   - **Unreviewed detections remain in `PENDING_REVIEW`.** The system strictly prohibits automatically rejecting unreviewed candidate detections.
   - **Cross-view 2D bounding box deduplication is excluded.** 2D pixel coordinates across different camera viewpoints cannot be geometrically deduplicated without 3D spatial reconstruction.
6. **Zero-Fabrication Mandate & Unverified Catalog Status:**
   The reference catalog contains unverified placeholder estimates (15 populated of 18 combinations). If a confirmed defect has no verified catalog rate, the system strictly sets `status = "Repair estimate unavailable"` and `min_adjusted_price = None`.

---

## 2. Complete Executable Pydantic Schemas

```python
"""
AutoValue v2 - Domain Schemas (Pydantic v2)
Package: autovalue.domain.schemas
"""

from __future__ import annotations
from enum import Enum
from typing import Literal, Optional, Any
from datetime import datetime
import uuid
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, field_validator, model_validator


# ==============================================================================
# ENUMERATIONS
# ==============================================================================

class CarDDClassEnum(str, Enum):
    """The authentic 6 defect classes from the CarDD damage dataset."""
    DENT = "dent"
    SCRATCH = "scratch"
    CRACK = "crack"
    GLASS_SHATTER = "glass_shatter"
    LAMP_BROKEN = "lamp_broken"
    TIRE_FLAT = "tire_flat"


class DefectSeverityEnum(str, Enum):
    """Severity ratings for physical automobile damage."""
    MINOR = "minor"
    MODERATE = "moderate"
    SEVERE = "severe"


class ReviewActionEnum(str, Enum):
    """Explicit action taken by the human appraiser on a candidate detection."""
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"


class DefectSourceEnum(str, Enum):
    """Provenance origin of a confirmed defect."""
    YOLO_CONFIRMED = "yolo_confirmed"
    HUMAN_MANUAL_ENTRY = "human_manual_entry"


class ViewpointEnum(str, Enum):
    """Camera viewpoints for exterior appraisal."""
    FRONT = "front"
    REAR = "rear"
    SIDE_LEFT = "side_left"
    SIDE_RIGHT = "side_right"
    ENGINE_BAY = "engine_bay"
    INTERIOR = "interior"
    UNSPECIFIED = "unspecified"


class DamagePerceptionStatusEnum(str, Enum):
    """Operational status of the computer vision perception layer."""
    PERCEPTION_UNAVAILABLE = "PERCEPTION_UNAVAILABLE"
    ZERO_DETECTIONS_LOGGED = "ZERO_DETECTIONS_LOGGED"
    CANDIDATE_DEFECTS_DETECTED = "CANDIDATE_DEFECTS_DETECTED"


class HumanReviewStatusEnum(str, Enum):
    """State of the human appraiser review process."""
    PENDING_REVIEW = "PENDING_REVIEW"
    REVIEW_IN_PROGRESS = "REVIEW_IN_PROGRESS"
    REVIEW_COMPLETED = "REVIEW_COMPLETED"


class RepairEstimateStatusEnum(str, Enum):
    """Status of the Tier 3 repair cost calculation."""
    CALCULATED = "Calculated"
    NO_DEFECTS_CONFIRMED = "No defects confirmed"
    UNAVAILABLE = "Repair estimate unavailable"


# ==============================================================================
# TIER 1: VEHICLE SPECIFICATIONS & BASE PRICE SCHEMAS
# ==============================================================================

# Exact feature names and order as fitted in models/catboost_price_model.pkl
CATBOOST_PIPELINE_FEATURE_ORDER = [
    "brand",
    "model",
    "vehicle_age",
    "km_driven",
    "seller_type",
    "fuel_type",
    "transmission_type",
    "mileage",
    "engine",
    "max_power",
    "seats"
]


class VehicleSpecification(BaseModel):
    """
    Validates input vehicle specifications against CarDekho empirical bounds.
    Preserves exact 11 CatBoost features. Resolves input consistency by allowing
    optional secondary technical specs which map to NaN for pipeline median imputation.
    """
    # 1. brand
    brand: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Automobile manufacturer name (e.g. Maruti, Hyundai, Honda)"
    )

    # 2. model
    model: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Vehicle model designation (e.g. Swift, i20, City)"
    )

    # 3. vehicle_age
    vehicle_age: int = Field(
        ...,
        ge=0,
        le=30,
        description="Vehicle age in years from initial registration"
    )

    # 4. km_driven
    km_driven: int = Field(
        ...,
        ge=100,
        le=1_000_000,
        description="Total odometer reading in kilometers"
    )

    # 5. seller_type
    seller_type: Literal["Dealer", "Individual", "Trustmark Dealer"] = Field(
        ...,
        description="Selling entity classification"
    )

    # 6. fuel_type
    fuel_type: Literal["Diesel", "Petrol", "CNG", "LPG", "Electric"] = Field(
        ...,
        description="Powertrain fuel classification"
    )

    # 7. transmission_type
    transmission_type: Literal["Manual", "Automatic"] = Field(
        ...,
        description="Gearbox transmission type"
    )

    # 8. mileage (Optional: if omitted, pipeline SimpleImputer applies median)
    mileage: Optional[float] = Field(
        default=None,
        ge=4.0,
        le=45.0,
        description="Fuel economy in kmpl or km/kg (Optional: defaults to model median imputation)"
    )

    # 9. engine (Optional: if omitted, pipeline SimpleImputer applies median)
    engine: Optional[float] = Field(
        default=None,
        ge=600.0,
        le=6000.0,
        description="Engine displacement in CC (Optional: defaults to model median imputation)"
    )

    # 10. max_power (Optional: if omitted, pipeline SimpleImputer applies median)
    max_power: Optional[float] = Field(
        default=None,
        ge=20.0,
        le=700.0,
        description="Engine power output in bhp (Optional: defaults to model median imputation)"
    )

    # 11. seats (Optional: if omitted, pipeline SimpleImputer applies median)
    seats: Optional[float] = Field(
        default=None,
        ge=2.0,
        le=10.0,
        description="Seating capacity (Optional: defaults to model median imputation)"
    )

    @field_validator("brand", mode="before")
    @classmethod
    def normalize_brand(cls, v: Any) -> str:
        if isinstance(v, str):
            return v.strip().title()
        return str(v)

    @field_validator("model", mode="before")
    @classmethod
    def normalize_model(cls, v: Any) -> str:
        if isinstance(v, str):
            return v.strip().title()
        return str(v)

    def to_catboost_dict(self) -> dict[str, Any]:
        """Returns dictionary preserving exact CatBoost training feature order."""
        return {
            "brand": self.brand,
            "model": self.model,
            "vehicle_age": self.vehicle_age,
            "km_driven": self.km_driven,
            "seller_type": self.seller_type,
            "fuel_type": self.fuel_type,
            "transmission_type": self.transmission_type,
            "mileage": self.mileage if self.mileage is not None else np.nan,
            "engine": self.engine if self.engine is not None else np.nan,
            "max_power": self.max_power if self.max_power is not None else np.nan,
            "seats": self.seats if self.seats is not None else np.nan,
        }

    def to_catboost_df(self) -> pd.DataFrame:
        """
        Constructs a single-row DataFrame formatted for the trained CatBoost pipeline.
        Numeric columns with None are represented as np.nan to activate SimpleImputer(strategy='median').
        """
        data = self.to_catboost_dict()
        df = pd.DataFrame([data], columns=CATBOOST_PIPELINE_FEATURE_ORDER)
        return df


class BasePricePrediction(BaseModel):
    """
    Output payload from PricingService representing undamaged baseline market value.
    Confidence intervals are explicitly marked pending empirical validation.
    """
    predicted_price_inr: float = Field(..., gt=0, description="Base market value in INR via np.expm1()")
    log_prediction: float = Field(..., description="Raw log-scale pipeline prediction ln(1+Price)")
    lower_bound_inr: Optional[float] = Field(default=None, description="Pending calibrated interval formula")
    upper_bound_inr: Optional[float] = Field(default=None, description="Pending calibrated interval formula")
    confidence_interval_status: str = Field(
        default="PENDING_EMPIRICAL_CALIBRATION",
        description="Status noting that RMSE was reported in INR space; calibrated interval formula pending"
    )
    features_used: dict[str, Any] = Field(..., description="Snapshot of the 11 features passed to pipeline")
    model_version: str = Field(default="catboost_v1_0191ad31", description="Model checkpoint signature")
    inference_time_ms: float = Field(..., ge=0, description="CPU latency in milliseconds")


# ==============================================================================
# TIER 2: COMPUTER VISION PERCEPTION & HUMAN REVIEW SCHEMAS
# ==============================================================================

class UploadedImage(BaseModel):
    """Metadata for uploaded appraisal photographs."""
    image_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    file_name: str
    mime_type: str
    width: int = Field(..., gt=0)
    height: int = Field(..., gt=0)
    sha256_hash: str = Field(..., min_length=64, max_length=64)
    perceptual_hash: Optional[str] = None
    viewpoint: ViewpointEnum = ViewpointEnum.UNSPECIFIED
    authenticity_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class DamageDetection(BaseModel):
    """
    Candidate bounding box emitted by DamagePerceptionService.
    Must be reviewed by human appraiser before any downstream use.
    """
    detection_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    image_id: str
    damage_class: CarDDClassEnum
    confidence: float = Field(..., ge=0.25, le=1.0)
    # Bounding box normalized coordinates [x_min, y_min, x_max, y_max] in [0.0, 1.0]
    bbox_xyxy: list[float] = Field(..., min_length=4, max_length=4)
    viewpoint: ViewpointEnum = ViewpointEnum.UNSPECIFIED
    review_status: HumanReviewStatusEnum = HumanReviewStatusEnum.PENDING_REVIEW

    @field_validator("bbox_xyxy")
    @classmethod
    def validate_coordinates(cls, v: list[float]) -> list[float]:
        x1, y1, x2, y2 = v
        if not (0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0):
            raise ValueError(f"Invalid normalized coordinates: {v}. Must satisfy 0 <= x1 < x2 <= 1.")
        return v


class HumanReviewDecision(BaseModel):
    """Explicit decision recorded by appraiser for a single candidate detection."""
    detection_id: str
    action: ReviewActionEnum
    severity: DefectSeverityEnum = DefectSeverityEnum.MINOR
    audit_reason: Optional[str] = None
    reviewer_id: str = "appraiser_default"
    reviewed_at: datetime = Field(default_factory=datetime.utcnow)


class ConfirmedDefect(BaseModel):
    """Physical defect verified by human appraiser or logged manually."""
    defect_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    damage_class: CarDDClassEnum
    severity: DefectSeverityEnum
    source: DefectSourceEnum
    detection_reference: Optional[str] = None
    image_id: Optional[str] = None
    confirmed_by: str = "certified_appraiser"
    confirmed_at: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None


# ==============================================================================
# TIER 3: REPAIR ESTIMATION & VALUATION SCHEMAS
# ==============================================================================

class RepairCostItem(BaseModel):
    """Line item repair lookup (unverified placeholder pending empirical audit)."""
    defect_id: str
    damage_class: CarDDClassEnum
    severity: DefectSeverityEnum
    component_affected: str = "Exterior Panel"
    labor_cost_min: float = Field(..., ge=0)
    labor_cost_max: float = Field(..., ge=0)
    parts_cost_min: float = Field(..., ge=0)
    parts_cost_max: float = Field(..., ge=0)
    catalog_reference_id: str
    verification_status: str = "UNVERIFIED_PLACEHOLDER"


class RepairEstimate(BaseModel):
    """
    Tier 3 repair estimation output enforcing the Zero-Fabrication Mandate.
    When status is UNAVAILABLE, min and max totals MUST be None.
    """
    status: RepairEstimateStatusEnum
    items: list[RepairCostItem] = Field(default_factory=list)
    total_repair_min: Optional[float] = Field(default=None, ge=0)
    total_repair_max: Optional[float] = Field(default=None, ge=0)
    currency: Literal["INR"] = "INR"
    provenance_note: str

    @model_validator(mode="after")
    def enforce_zero_fabrication(self) -> RepairEstimate:
        if self.status == RepairEstimateStatusEnum.UNAVAILABLE:
            if self.total_repair_min is not None or self.total_repair_max is not None:
                raise ValueError("Zero-Fabrication Mandate: Totals must be None when repair estimate is unavailable.")
        elif self.status == RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED:
            self.total_repair_min = 0.0
            self.total_repair_max = 0.0
        elif self.status == RepairEstimateStatusEnum.CALCULATED:
            if self.total_repair_min is None or self.total_repair_max is None:
                raise ValueError("Calculated repair estimate must contain total_repair_min and total_repair_max.")
            if self.total_repair_min > self.total_repair_max:
                raise ValueError("total_repair_min cannot exceed total_repair_max.")
        return self


class IndicativeValuationRange(BaseModel):
    """
    The indicative repair-adjusted valuation range.
    Adjusted Min = Base Price - Max Repair Cost.
    Adjusted Max = Base Price - Min Repair Cost.
    """
    base_price_inr: float = Field(..., gt=0)
    min_adjusted_price_inr: Optional[float] = Field(default=None, gt=0)
    max_adjusted_price_inr: Optional[float] = Field(default=None, gt=0)
    repair_estimate_status: RepairEstimateStatusEnum
    deduction_rationale: str

    @model_validator(mode="after")
    def validate_adjusted_bounds(self) -> IndicativeValuationRange:
        if self.repair_estimate_status == RepairEstimateStatusEnum.UNAVAILABLE:
            if self.min_adjusted_price_inr is not None or self.max_adjusted_price_inr is not None:
                raise ValueError("Adjusted price bounds must be None when repair estimate is unavailable.")
        elif self.min_adjusted_price_inr is not None and self.max_adjusted_price_inr is not None:
            if self.min_adjusted_price_inr > self.max_adjusted_price_inr:
                raise ValueError("min_adjusted_price cannot exceed max_adjusted_price.")
            if self.max_adjusted_price_inr > self.base_price_inr:
                raise ValueError("Adjusted price cannot exceed undamaged Tier 1 base price.")
        return self


# ==============================================================================
# FINAL AGGREGATE APPRAISAL REPORT SCHEMA
# ==============================================================================

class FinalAppraisalReport(BaseModel):
    """Master aggregate appraisal payload synthesized by AppraisalService."""
    appraisal_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Tier 1
    tier1_base_price: BasePricePrediction

    # Tier 2
    perception_status: DamagePerceptionStatusEnum
    raw_detections_count: int
    pending_review_count: int
    confirmed_defects: list[ConfirmedDefect]
    rejected_detections_count: int

    # Tier 3
    tier3_repair_estimate: RepairEstimate
    indicative_valuation: IndicativeValuationRange

    # Auxiliary & Explanation
    explanation_narrative: Optional[str] = None

    # Governance
    governance_compliance: bool = True
    governance_log: list[str] = Field(default_factory=list)
```
