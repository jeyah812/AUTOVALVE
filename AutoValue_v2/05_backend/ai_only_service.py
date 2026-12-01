"""Isolated AI_ONLY_DEMO appraisal orchestrator keeping Phase 7B/8 governance untouched."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import threading
from typing import Any, Optional, Union
from uuid import uuid4

try:
    from .ai_only_gemini_service import AiOnlyGeminiService
    from .ai_only_schemas import (
        AiDamageAssessmentBatch,
        AiOnlyAppraisalReport,
        AiUploadedImageSummary,
    )
    from .ai_only_valuation import calculate_provisional_valuation
    from .damage_schemas import DamageDetectionBatch, UploadedImage
    from .damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from .pricing_service import PricingService
    from .review_exceptions import ReviewSessionNotFoundError
    from .review_schemas import DuplicateImageNotice
    from .schemas import VehicleSpecification
    from .yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER
except ImportError:
    from ai_only_gemini_service import AiOnlyGeminiService
    from ai_only_schemas import (
        AiDamageAssessmentBatch,
        AiOnlyAppraisalReport,
        AiUploadedImageSummary,
    )
    from ai_only_valuation import calculate_provisional_valuation
    from damage_schemas import DamageDetectionBatch, UploadedImage
    from damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from pricing_service import PricingService
    from review_exceptions import ReviewSessionNotFoundError
    from review_schemas import DuplicateImageNotice
    from schemas import VehicleSpecification
    from yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER


@dataclass(frozen=True)
class _AiDemoSessionRecord:
    report: AiOnlyAppraisalReport
    uploaded_images: tuple[UploadedImage, ...]


def _detect_duplicate_image_notices(
    images: Sequence[UploadedImage],
) -> tuple[DuplicateImageNotice, ...]:
    by_hash: dict[str, list[UploadedImage]] = {}
    for img in images:
        by_hash.setdefault(img.sha256_hash, []).append(img)
    notices: list[DuplicateImageNotice] = []
    for sha, group in by_hash.items():
        if len(group) < 2:
            continue
        primary = group[0]
        dups = group[1:]
        notices.append(
            DuplicateImageNotice(
                sha256_hash=sha,
                primary_image_id=primary.image_id,
                primary_vehicle_view=primary.vehicle_view,
                duplicate_image_ids=tuple(d.image_id for d in dups),
                duplicate_vehicle_views=tuple(d.vehicle_view for d in dups),
                message=(
                    f"Identical image checksum ({sha[:12]}...) uploaded across multiple views "
                    f"({primary.vehicle_view.value}, {', '.join(d.vehicle_view.value for d in dups)})."
                ),
            )
        )
    return tuple(notices)


class AiOnlyAppraisalService:
    """
    Executes the end-to-end AI_ONLY_DEMO workflow in strict isolation from HumanReviewService:
      1. Tier 1 CatBoost immutable base valuation
      2. Optional CarDD YOLO11s damage perception (CPU/GPU)
      3. Preliminary Gemini explanation
      4. Multimodal Gemini damage assessment (severity + INR repair bounds + deduction)
      5. Validated deduplicated provisional price adjustment (AI_ESTIMATED_PROVISIONAL)
      6. Final Gemini appraisal explanation
    """

    def __init__(
        self,
        pricing_service: Optional[PricingService] = None,
        damage_service: Optional[DamageDetectionService] = None,
        ai_gemini_service: Optional[AiOnlyGeminiService] = None,
    ) -> None:
        self._pricing_service = pricing_service or PricingService(verify_hash=True)
        self._damage_service = damage_service
        self._ai_gemini_service = ai_gemini_service or AiOnlyGeminiService()
        self._sessions: dict[str, _AiDemoSessionRecord] = {}
        self._lock = threading.Lock()

    @property
    def perception_configured(self) -> bool:
        return self._damage_service is not None

    def run_appraisal(
        self,
        spec: Union[VehicleSpecification, dict[str, Any]],
        uploaded_images: Sequence[UploadedImage] = (),
        conf_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    ) -> AiOnlyAppraisalReport:
        session_id = str(uuid4())
        pricing_response = self._pricing_service.predict_base_price(spec)
        images_tuple = tuple(uploaded_images)
        dup_notices = _detect_duplicate_image_notices(images_tuple)

        detection_batch: Optional[DamageDetectionBatch] = None
        if images_tuple and self._damage_service is not None:
            detection_batch = self._damage_service.detect_defects(
                images=images_tuple,
                conf_threshold=conf_threshold,
            )
            perception_active = True
            model_id: Optional[str] = EXPECTED_CARDD_MODEL_IDENTIFIER
        elif images_tuple:
            perception_active = False
            model_id = None
        else:
            perception_active = self._damage_service is not None
            model_id = EXPECTED_CARDD_MODEL_IDENTIFIER if self._damage_service is not None else None

        preliminary = self._ai_gemini_service.generate_preliminary_explanation(
            pricing=pricing_response,
            detection_batch=detection_batch,
            perception_available=perception_active,
        )

        raw_assessment_batch = self._ai_gemini_service.assess_damage(
            pricing=pricing_response,
            detection_batch=detection_batch,
            uploaded_images=images_tuple,
            perception_available=perception_active,
        )

        final_assessments, provisional_valuation = calculate_provisional_valuation(
            predicted_base_price_inr=pricing_response.predicted_base_price,
            assessments=raw_assessment_batch.assessments,
        )

        assessment_batch = AiDamageAssessmentBatch(
            status=raw_assessment_batch.status,
            requested_model=raw_assessment_batch.requested_model,
            model_used=raw_assessment_batch.model_used,
            assessments=final_assessments,
            raw_response_excerpt=raw_assessment_batch.raw_response_excerpt,
            parsed_valid=raw_assessment_batch.parsed_valid,
            validation_warnings=raw_assessment_batch.validation_warnings,
            notice=raw_assessment_batch.notice,
            generated_at=raw_assessment_batch.generated_at,
        )

        final_narrative = self._ai_gemini_service.generate_final_explanation(
            pricing=pricing_response,
            detection_batch=detection_batch,
            assessment_batch=assessment_batch,
            provisional_valuation=provisional_valuation,
        )

        uploaded_summaries = tuple(
            AiUploadedImageSummary(
                image_id=img.image_id,
                file_name=img.file_name,
                mime_type=img.mime_type,
                width=img.width,
                height=img.height,
                vehicle_view=img.vehicle_view,
                sha256_hash=img.sha256_hash,
                image_url=f"/api/ai-demo/appraisals/{session_id}/images/{img.image_id}",
            )
            for img in images_tuple
        )

        report = AiOnlyAppraisalReport(
            session_id=session_id,
            tier1_pricing=pricing_response,
            perception_available=perception_active,
            cardd_model_identifier=model_id,
            detection_batch=detection_batch,
            uploaded_images=uploaded_summaries,
            duplicate_image_notices=dup_notices,
            preliminary_explanation=preliminary,
            damage_assessment=assessment_batch,
            provisional_valuation=provisional_valuation,
            final_explanation=final_narrative,
        )
        with self._lock:
            self._sessions[session_id] = _AiDemoSessionRecord(
                report=report,
                uploaded_images=images_tuple,
            )
        return report

    def get_report(self, session_id: str) -> AiOnlyAppraisalReport:
        with self._lock:
            rec = self._sessions.get(session_id)
        if rec is None:
            raise ReviewSessionNotFoundError(
                f"AI-only appraisal session '{session_id}' was not found."
            )
        return rec.report

    def get_uploaded_image(self, session_id: str, image_id: str) -> UploadedImage:
        with self._lock:
            rec = self._sessions.get(session_id)
        if rec is None:
            raise ReviewSessionNotFoundError(
                f"AI-only appraisal session '{session_id}' was not found."
            )
        for img in rec.uploaded_images:
            if img.image_id == image_id:
                return img
        raise ReviewSessionNotFoundError(
            f"Image '{image_id}' was not found in AI-only appraisal session '{session_id}'."
        )
