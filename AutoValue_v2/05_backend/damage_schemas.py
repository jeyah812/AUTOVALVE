"""Typed contracts for image ingestion and CarDD damage perception."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from types import MappingProxyType
from typing import Literal, Mapping
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


EXPECTED_CARDD_CLASSES: Mapping[int, str] = MappingProxyType(
    {
        0: "dent",
        1: "scratch",
        2: "crack",
        3: "glass_shatter",
        4: "lamp_broken",
        5: "tire_flat",
    }
)


class VehicleView(str, Enum):
    FRONT = "front"
    REAR = "rear"
    SIDE_LEFT = "side_left"
    SIDE_RIGHT = "side_right"
    ENGINE_BAY = "engine_bay"
    INTERIOR = "interior"
    UNSPECIFIED = "unspecified"


class CarDDDamageClass(str, Enum):
    DENT = "dent"
    SCRATCH = "scratch"
    CRACK = "crack"
    GLASS_SHATTER = "glass_shatter"
    LAMP_BROKEN = "lamp_broken"
    TIRE_FLAT = "tire_flat"


class DetectionReviewStatus(str, Enum):
    PENDING_REVIEW = "PENDING_REVIEW"


class DetectionRunStatus(str, Enum):
    NO_IMAGES_PROVIDED = "NO_IMAGES_PROVIDED"
    ZERO_DETECTIONS_LOGGED = "ZERO_DETECTIONS_LOGGED"
    CANDIDATE_DEFECTS_DETECTED = "CANDIDATE_DEFECTS_DETECTED"


class PerceptionSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )


class UploadedImage(PerceptionSchema):
    image_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    file_name: str = Field(min_length=1)
    original_reference: str = Field(min_length=1)
    mime_type: Literal["image/jpeg", "image/png", "image/webp"]
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    vehicle_view: VehicleView = VehicleView.UNSPECIFIED
    sha256_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    image_bytes: bytes = Field(repr=False, exclude=True)


class BoundingBox(PerceptionSchema):
    bbox_xyxy: tuple[float, float, float, float]

    @field_validator("bbox_xyxy")
    @classmethod
    def validate_normalized_coordinates(
        cls,
        coordinates: tuple[float, float, float, float],
    ) -> tuple[float, float, float, float]:
        x1, y1, x2, y2 = coordinates
        if not (0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0):
            raise ValueError(
                "Bounding box must be normalized and satisfy "
                "0 <= x_min < x_max <= 1 and 0 <= y_min < y_max <= 1."
            )
        return coordinates


class InferencePrediction(BoundingBox):
    class_id: int = Field(ge=0, le=5)
    confidence: float = Field(ge=0.25, le=1.0)


class ImageInferenceResult(PerceptionSchema):
    image_id: str = Field(min_length=1)
    model_identifier: str = Field(min_length=1)
    inference_time_ms: float = Field(ge=0)
    predictions: tuple[InferencePrediction, ...] = Field(default_factory=tuple)


class DamageDetection(BoundingBox):
    detection_id: str = Field(default_factory=lambda: str(uuid4()))
    image_id: str = Field(min_length=1)
    image_reference: str = Field(min_length=1)
    vehicle_view: VehicleView
    damage_class: CarDDDamageClass
    confidence: float = Field(ge=0.25, le=1.0)
    model_identifier: str = Field(min_length=1)
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    review_status: Literal[DetectionReviewStatus.PENDING_REVIEW] = (
        DetectionReviewStatus.PENDING_REVIEW
    )


class ImageInferenceSummary(PerceptionSchema):
    image_id: str = Field(min_length=1)
    image_reference: str = Field(min_length=1)
    vehicle_view: VehicleView
    model_identifier: str = Field(min_length=1)
    inference_time_ms: float = Field(ge=0)
    detection_count: int = Field(ge=0)


class DamageDetectionBatch(PerceptionSchema):
    status: DetectionRunStatus
    image_results: tuple[ImageInferenceSummary, ...] = Field(default_factory=tuple)
    detections: tuple[DamageDetection, ...] = Field(default_factory=tuple)
    interpretation_note: str = (
        "Detections are unreviewed candidates. Zero detections do not establish "
        "that a vehicle is undamaged."
    )
