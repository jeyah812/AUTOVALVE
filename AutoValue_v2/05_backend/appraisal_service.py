"""Central in-process Phase 8 appraisal orchestrator enforcing trusted custody."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import threading
from typing import Any, Optional, Union

try:
    from .appraisal_schemas import FinalAppraisalReport
    from .damage_schemas import DamageDetection, UploadedImage
    from .damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from .gemini_service import GeminiExplanationService
    from .governance_service import GovernanceService
    from .human_review_service import HumanReviewService
    from .pricing_service import PricingService
    from .repair_service import RepairEstimationService
    from .review_exceptions import (
        GovernanceViolationError,
        ReviewSessionNotFoundError,
        UnreviewedDetectionsPendingError,
    )
    from .review_schemas import (
        ConfirmedDefect,
        HumanReviewDecision,
        HumanReviewResult,
        HumanReviewSession,
        HumanReviewStatusEnum,
    )
    from .schemas import PricingResponse, VehicleSpecification
    from .yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER
except ImportError:
    from appraisal_schemas import FinalAppraisalReport
    from damage_schemas import DamageDetection, UploadedImage
    from damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from gemini_service import GeminiExplanationService
    from governance_service import GovernanceService
    from human_review_service import HumanReviewService
    from pricing_service import PricingService
    from repair_service import RepairEstimationService
    from review_exceptions import (
        GovernanceViolationError,
        ReviewSessionNotFoundError,
        UnreviewedDetectionsPendingError,
    )
    from review_schemas import (
        ConfirmedDefect,
        HumanReviewDecision,
        HumanReviewResult,
        HumanReviewSession,
        HumanReviewStatusEnum,
    )
    from schemas import PricingResponse, VehicleSpecification
    from yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER


@dataclass
class _AppraisalSessionContext:
    """Authoritative server-side context preserving Tier 1, Tier 2, and review custody."""

    session_id: str
    pricing_response: PricingResponse
    perception_available: bool
    cardd_model_identifier: Optional[str]
    uploaded_images: tuple[UploadedImage, ...]
    latest_result: Optional[HumanReviewResult] = None
    final_report: Optional[FinalAppraisalReport] = None


class AppraisalService:
    """
    Facade orchestrating:
      Pricing -> Ordered Perception & Baseline Custody -> Human Review ->
      Governance -> Strict Tier 3 Repair Estimation -> Optional Gemini Narrative -> Final Report.
    """

    def __init__(
        self,
        pricing_service: Optional[PricingService] = None,
        damage_service: Optional[DamageDetectionService] = None,
        review_service: Optional[HumanReviewService] = None,
        governance_service: Optional[GovernanceService] = None,
        repair_service: Optional[RepairEstimationService] = None,
        gemini_service: Optional[GeminiExplanationService] = None,
    ) -> None:
        self._pricing_service = pricing_service or PricingService(verify_hash=True)
        self._damage_service = damage_service
        self._review_service = review_service or HumanReviewService()
        self._governance_service = governance_service or GovernanceService(
            review_service=self._review_service
        )
        self._repair_service = repair_service or RepairEstimationService()
        self._gemini_service = gemini_service or GeminiExplanationService()
        self._contexts: dict[str, _AppraisalSessionContext] = {}
        self._session_locks: dict[str, threading.RLock] = {}
        self._lock = threading.RLock()

    @property
    def perception_configured(self) -> bool:
        """Whether an authenticated CarDD perception service is mounted."""
        return self._damage_service is not None

    def start_session(
        self,
        spec: Union[VehicleSpecification, dict[str, Any]],
        uploaded_images: Sequence[UploadedImage] = (),
        conf_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        actor: str = "system",
    ) -> HumanReviewSession:
        """
        Execute Tier 1 pricing, initialize trusted Phase 7B perception/no-perception
        session custody, and bind server-side appraisal context.
        """
        pricing_response = self._pricing_service.predict_base_price(spec)
        images_tuple = tuple(uploaded_images)

        if images_tuple and self._damage_service is not None:
            session = self._review_service.create_session_with_perception(
                damage_service=self._damage_service,
                images=images_tuple,
                pricing_response=pricing_response,
                conf_threshold=conf_threshold,
                perception_available=True,
                actor=actor,
            )
            perception_active = True
            model_id: Optional[str] = EXPECTED_CARDD_MODEL_IDENTIFIER
        elif images_tuple:
            # Uploaded images without authentic local weights -> PERCEPTION_UNAVAILABLE
            session = self._review_service.create_session(
                detection_batch=None,
                images=images_tuple,
                perception_available=False,
                actor=actor,
                pricing_response=pricing_response,
            )
            perception_active = False
            model_id = None
        else:
            # No images uploaded -> NO_IMAGES_PROVIDED (no perception execution)
            session = self._review_service.create_session(
                detection_batch=None,
                images=(),
                perception_available=True,
                actor=actor,
                pricing_response=pricing_response,
            )
            perception_active = True
            model_id = None

        with self._lock:
            self._contexts[session.session_id] = _AppraisalSessionContext(
                session_id=session.session_id,
                pricing_response=pricing_response,
                perception_available=perception_active,
                cardd_model_identifier=model_id,
                uploaded_images=images_tuple,
            )
            self._session_locks.setdefault(session.session_id, threading.RLock())
        return session

    def get_session_state(self, session_id: str) -> dict[str, Any]:
        """Return full server-side session state for inspection/API serialization."""
        session_lock = self._get_session_lock(session_id)
        with session_lock:
            ctx = self._get_context(session_id)
            session = self._review_service.get_session(session_id)
            pending = self._review_service.get_pending_detections(session_id)
            return {
                "session": session,
                "pricing_response": ctx.pricing_response,
                "pending_detections": pending,
                "latest_result": ctx.latest_result,
                "final_report": ctx.final_report,
                "perception_available": ctx.perception_available,
                "cardd_model_identifier": ctx.cardd_model_identifier,
            }

    def get_uploaded_image(self, session_id: str, image_id: str) -> UploadedImage:
        """Retrieve a session-owned UploadedImage safely by image_id."""
        with self._get_session_lock(session_id):
            ctx = self._get_context(session_id)
            for img in ctx.uploaded_images:
                if img.image_id == image_id:
                    return img
        raise ReviewSessionNotFoundError(
            f"Image '{image_id}' was not found in appraisal session '{session_id}'."
        )

    def submit_review(
        self,
        session_id: str,
        decisions: Sequence[HumanReviewDecision] = (),
        manual_defects: Sequence[ConfirmedDefect] = (),
        confirm_undamaged: bool = False,
        reviewer_id: str = "appraiser_default",
    ) -> HumanReviewResult:
        """Submit human review decisions and retain exact service-issued current_result."""
        with self._get_session_lock(session_id):
            ctx = self._get_context(session_id)
            result = self._review_service.submit_review_decisions(
                session_id=session_id,
                decisions=decisions,
                manual_defects=manual_defects,
                confirm_undamaged=confirm_undamaged,
                reviewer_id=reviewer_id,
            )
            ctx.latest_result = result
            ctx.final_report = None
            return result

    def finalize_appraisal(self, session_id: str) -> FinalAppraisalReport:
        """
        Enforce GovernanceService against server-held current_result before
        computing strict Tier 3 repair estimation and optional Gemini explanation.
        Never accepts caller-supplied HumanReviewResult payloads.
        """
        with self._get_session_lock(session_id):
            ctx = self._get_context(session_id)
            session = self._review_service.get_session(session_id)

            if ctx.latest_result is None:
                if session.pending_detection_ids:
                    raise UnreviewedDetectionsPendingError(
                        "Cannot finalize appraisal while candidate detections remain pending review."
                    )
                raise GovernanceViolationError(
                    "Review decisions or undamaged/manual confirmation must be submitted "
                    "before finalizing appraisal."
                )

            if ctx.latest_result.review_status is not HumanReviewStatusEnum.REVIEW_COMPLETED:
                if ctx.latest_result.pending_review_count > 0:
                    raise UnreviewedDetectionsPendingError(
                        "Cannot finalize appraisal while candidate detections remain pending."
                    )

            # Pass exact service-issued current_result instance to GovernanceService
            audit_log = self._governance_service.assert_ready_for_downstream_appraisal(
                pricing_response=ctx.pricing_response,
                detection_batch=session.detection_batch,
                review_result=ctx.latest_result,
                perception_available=ctx.perception_available,
            )

            # Verify Tier 1 predicted_base_price invariance
            base_price = ctx.pricing_response.predicted_base_price
            repair_estimate, indicative_valuation = (
                self._repair_service.calculate_repair_estimate(
                    confirmed_defects=ctx.latest_result.confirmed_defects,
                    assessment_state=ctx.latest_result.assessment_state,
                    base_price_inr=base_price,
                    review_result=ctx.latest_result,
                    governance_audit=audit_log,
                )
            )

            explanation = self._gemini_service.generate_explanation(
                pricing=ctx.pricing_response,
                review_result=ctx.latest_result,
                repair_estimate=repair_estimate,
                indicative_valuation=indicative_valuation,
                governance_audit=audit_log,
            )

            report = FinalAppraisalReport(
                session_id=session_id,
                tier1_pricing=ctx.pricing_response,
                assessment_state=ctx.latest_result.assessment_state,
                review_status=ctx.latest_result.review_status,
                perception_available=ctx.latest_result.perception_available,
                raw_detections_count=ctx.latest_result.raw_detections_count,
                pending_review_count=ctx.latest_result.pending_review_count,
                confirmed_yolo_defects_count=ctx.latest_result.confirmed_yolo_defects_count,
                rejected_detections_count=ctx.latest_result.rejected_detections_count,
                manual_defects_count=ctx.latest_result.manual_defects_count,
                confirmed_defects=ctx.latest_result.confirmed_defects,
                duplicate_image_notices=ctx.latest_result.duplicate_image_notices,
                undamaged_confirmed=ctx.latest_result.undamaged_confirmed,
                cardd_model_identifier=ctx.cardd_model_identifier,
                tier3_repair_estimate=repair_estimate,
                indicative_valuation=indicative_valuation,
                gemini_explanation=explanation,
                governance_audit=audit_log,
            )
            ctx.final_report = report
            return report

    def _get_session_lock(self, session_id: str) -> threading.RLock:
        with self._lock:
            if session_id not in self._contexts:
                raise ReviewSessionNotFoundError(
                    f"Appraisal session '{session_id}' was not found."
                )
            return self._session_locks.setdefault(session_id, threading.RLock())

    def _get_context(self, session_id: str) -> _AppraisalSessionContext:
        with self._lock:
            ctx = self._contexts.get(session_id)
        if ctx is None:
            raise ReviewSessionNotFoundError(
                f"Appraisal session '{session_id}' was not found."
            )
        return ctx
