"""Focused tests for Phase 7B human damage review, trusted lifecycle custody, and governance."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from io import BytesIO

import pytest
from PIL import Image
from pydantic import ValidationError

from damage_schemas import (
    EXPECTED_CARDD_CLASSES,
    CarDDDamageClass,
    DamageDetection,
    DamageDetectionBatch,
    DetectionReviewStatus,
    ImageInferenceResult,
    UploadedImage,
    VehicleView,
)
from damage_service import DamageDetectionService
from governance_service import GovernanceService
from human_review_service import HumanReviewService
from image_validation import validate_uploaded_image
from review_exceptions import (
    GovernanceViolationError,
    InvalidReviewDecisionError,
    ReviewSessionNotFoundError,
    UnknownDetectionError,
    UnreviewedDetectionsPendingError,
)
from review_schemas import (
    AssessmentStateEnum,
    ConfirmedDefect,
    DefectSeverityEnum,
    DefectSourceEnum,
    HumanReviewDecision,
    HumanReviewResult,
    HumanReviewSession,
    HumanReviewStatusEnum,
    ReviewActionEnum,
    capture_pricing_baseline,
)
from schemas import PricingResponse
from yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER

_CLASS_NAME_TO_ID = {name: cid for cid, name in EXPECTED_CARDD_CLASSES.items()}


def _make_png_bytes(color: tuple[int, int, int] = (20, 40, 60)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 48), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_uploaded_image(
    file_name: str,
    view: VehicleView,
    color: tuple[int, int, int] = (20, 40, 60),
    raw_bytes: bytes | None = None,
) -> UploadedImage:
    payload = raw_bytes if raw_bytes is not None else _make_png_bytes(color)
    return validate_uploaded_image(
        image_bytes=payload,
        file_name=file_name,
        vehicle_view=view,
        mime_type="image/png",
        original_reference=f"upload://{file_name}",
    )


def _sample_pricing_response(base_price: float = 469292.63) -> PricingResponse:
    return PricingResponse(
        predicted_base_price=base_price,
        currency="INR",
        model_identifier="catboost_price_model_v1_0191ad31",
        prediction_status="SUCCESS",
        confidence_interval_lower_bound=None,
        confidence_interval_upper_bound=None,
        confidence_interval_status="PENDING_EMPIRICAL_CALIBRATION",
        is_out_of_vocabulary=False,
        out_of_vocabulary_warning=None,
        features_used={
            "brand": "Maruti",
            "model": "Swift",
            "vehicle_age": 5,
            "km_driven": 45000,
            "seller_type": "Individual",
            "fuel_type": "Petrol",
            "transmission_type": "Manual",
            "mileage": 21.21,
            "engine": 1197.0,
            "max_power": 81.8,
            "seats": 5.0,
        },
        inference_time_ms=12.4,
        log_prediction=13.058984,
    )


def _make_stub_damage_service(
    predictions_by_image_id: dict[str, tuple[dict, ...]] | None = None,
) -> DamageDetectionService:
    preds_map = predictions_by_image_id or {}

    class StubAdapter:
        model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
        class_names = EXPECTED_CARDD_CLASSES

        def predict(self, image, confidence_threshold, config):
            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=5.0,
                predictions=preds_map.get(image.image_id, ()),
            )

    return DamageDetectionService(StubAdapter())


def _pred(
    damage_class: CarDDDamageClass = CarDDDamageClass.SCRATCH,
    confidence: float = 0.80,
    bbox: tuple[float, float, float, float] = (0.1, 0.2, 0.5, 0.6),
) -> dict:
    return {
        "class_id": _CLASS_NAME_TO_ID[damage_class.value],
        "confidence": confidence,
        "bbox_xyxy": bbox,
    }


def _start_ordered_session(
    review_svc: HumanReviewService,
    pricing: PricingResponse,
    images: list[UploadedImage],
    predictions_by_image_id: dict[str, tuple[dict, ...]] | None = None,
) -> HumanReviewSession:
    damage_svc = _make_stub_damage_service(predictions_by_image_id)
    return review_svc.create_session_with_perception(
        damage_service=damage_svc,
        images=images,
        pricing_response=pricing,
    )


class TestReviewDecisionValidation:
    """Tests schema rules on HumanReviewDecision and ConfirmedDefect."""

    @pytest.mark.parametrize("bad_reason", [None, "", "   "])
    def test_rejected_decision_requires_non_empty_audit_reason(self, bad_reason):
        with pytest.raises(ValidationError, match="audit_reason"):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.REJECTED,
                audit_reason=bad_reason,
            )

    def test_modified_decision_requires_class_or_severity_change(self):
        with pytest.raises(ValidationError, match="modified_damage_class"):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.MODIFIED,
            )

    def test_confirmed_decision_rejects_modified_class(self):
        with pytest.raises(ValidationError, match="MODIFIED"):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.CONFIRMED,
                modified_damage_class=CarDDDamageClass.DENT,
            )

    def test_invalid_severity_class_and_extra_fields_rejected(self):
        with pytest.raises(ValidationError):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.CONFIRMED,
                severity="catastrophic",  # type: ignore[arg-type]
            )
        with pytest.raises(ValidationError):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.MODIFIED,
                modified_damage_class="broken_door",  # type: ignore[arg-type]
            )
        with pytest.raises(ValidationError):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.CONFIRMED,
                unexpected_extra=123,  # type: ignore[call-arg]
            )

    def test_naive_timestamp_rejected_and_utc_preserved(self):
        naive_dt = datetime(2026, 11, 27, 12, 0, 0)
        with pytest.raises(ValidationError, match="timezone-aware"):
            HumanReviewDecision(
                detection_id="det-1",
                action=ReviewActionEnum.CONFIRMED,
                reviewed_at=naive_dt,
            )

        aware_dt = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)
        dec = HumanReviewDecision(
            detection_id="det-1",
            action=ReviewActionEnum.CONFIRMED,
            reviewer_id="appraiser_ananya",
            reviewed_at=aware_dt,
        )
        assert dec.reviewed_at == aware_dt
        assert dec.reviewer_id == "appraiser_ananya"


class TestHumanReviewServiceWorkflows:
    """Tests partial reviews, actions, duplicates, cross-view separation, and history."""

    def test_confirm_reject_and_modify_actions_with_identity_and_immutability(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        session = _start_ordered_session(
            review_svc,
            pricing,
            [img],
            {
                img.image_id: (
                    _pred(CarDDDamageClass.DENT, 0.85, (0.1, 0.1, 0.4, 0.4)),
                    _pred(CarDDDamageClass.SCRATCH, 0.45, (0.5, 0.2, 0.8, 0.5)),
                    _pred(CarDDDamageClass.SCRATCH, 0.65, (0.2, 0.6, 0.7, 0.9)),
                )
            },
        )
        batch = session.detection_batch
        assert batch is not None
        d1, d2, d3 = batch.detections
        assert session.review_status is HumanReviewStatusEnum.PENDING_REVIEW
        assert session.assessment_state is AssessmentStateEnum.DEFECTS_AWAITING_REVIEW
        assert len(review_svc.get_pending_detections(session.session_id)) == 3

        ts1 = datetime(2026, 11, 27, 10, 0, 0, tzinfo=timezone.utc)
        decisions = [
            HumanReviewDecision(
                detection_id=d1.detection_id,
                action=ReviewActionEnum.CONFIRMED,
                severity=DefectSeverityEnum.SEVERE,
                reviewer_id="appraiser_01",
                reviewed_at=ts1,
            ),
            HumanReviewDecision(
                detection_id=d2.detection_id,
                action=ReviewActionEnum.REJECTED,
                audit_reason="Specular paint reflection",
                reviewer_id="appraiser_01",
                reviewed_at=ts1,
            ),
            HumanReviewDecision(
                detection_id=d3.detection_id,
                action=ReviewActionEnum.MODIFIED,
                modified_damage_class=CarDDDamageClass.CRACK,
                severity=DefectSeverityEnum.MODERATE,
                audit_reason="Reclassified scratch to bumper crack",
                reviewer_id="appraiser_02",
                reviewed_at=ts1,
            ),
        ]

        result = review_svc.submit_review_decisions(
            session_id=session.session_id,
            decisions=decisions,
            reviewer_id="appraiser_02",
        )

        assert result.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert result.assessment_state is AssessmentStateEnum.DEFECTS_CONFIRMED
        assert result.pending_review_count == 0
        assert result.confirmed_yolo_defects_count == 2
        assert result.rejected_detections_count == 1
        assert [(d.damage_class, d.severity, d.confirmed_by) for d in result.confirmed_defects] == [
            (CarDDDamageClass.DENT, DefectSeverityEnum.SEVERE, "appraiser_01"),
            (CarDDDamageClass.CRACK, DefectSeverityEnum.MODERATE, "appraiser_02"),
        ]

        # Original Phase 7A detections remain frozen & PENDING_REVIEW
        assert all(
            orig.review_status is DetectionReviewStatus.PENDING_REVIEW
            for orig in batch.detections
        )

        audit_log = gov_svc.assert_ready_for_downstream_appraisal(
            pricing_response=pricing,
            detection_batch=batch,
            review_result=result,
            baseline_price_before_review=469292.63,
        )
        assert audit_log.governance_compliant is True
        assert audit_log.ready_for_downstream_appraisal is True
        assert audit_log.base_price_inr == 469292.63
        assert "TRUSTED_LIFECYCLE_CUSTODY_VERIFIED" in audit_log.checks_passed
        assert json.dumps(result.model_dump(mode="json"), allow_nan=False)
        assert json.dumps(audit_log.model_dump(mode="json"), allow_nan=False)

    def test_partial_review_retains_pending_detections_and_blocks_downstream(self):
        img = _make_uploaded_image("side.png", VehicleView.SIDE_LEFT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        session = _start_ordered_session(
            review_svc,
            pricing,
            [img],
            {
                img.image_id: (
                    _pred(CarDDDamageClass.DENT, 0.80),
                    _pred(CarDDDamageClass.CRACK, 0.70, (0.2, 0.3, 0.6, 0.7)),
                )
            },
        )
        batch = session.detection_batch
        assert batch is not None
        d1, d2 = batch.detections

        # Review only d1; d2 must remain strictly PENDING_REVIEW
        partial = review_svc.submit_review_decisions(
            session_id=session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d1.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                )
            ],
        )

        assert partial.review_status is HumanReviewStatusEnum.REVIEW_IN_PROGRESS
        assert partial.assessment_state is AssessmentStateEnum.DEFECTS_AWAITING_REVIEW
        assert partial.pending_review_count == 1
        assert partial.pending_detection_ids == (d2.detection_id,)
        pending = review_svc.get_pending_detections(session.session_id)
        assert [det.detection_id for det in pending] == [d2.detection_id]

        # Premature undamaged confirmation is blocked
        with pytest.raises(UnreviewedDetectionsPendingError):
            review_svc.submit_review_decisions(
                session_id=session.session_id,
                confirm_undamaged=True,
            )

        # Downstream governance blocks progression
        audit_log = gov_svc.audit_review_gate(pricing, batch, partial)
        assert audit_log.governance_compliant is False
        assert audit_log.ready_for_downstream_appraisal is False
        with pytest.raises(UnreviewedDetectionsPendingError):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, partial)

    def test_zero_detections_require_explicit_human_confirmation_or_manual_defect(self):
        img = _make_uploaded_image("clean.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        session = _start_ordered_session(review_svc, pricing, [img], {})
        batch = session.detection_batch

        # Without explicit confirm_undamaged=True, review stays pending and blocked
        unconfirmed = review_svc.submit_review_decisions(session.session_id)
        assert unconfirmed.review_status is HumanReviewStatusEnum.PENDING_REVIEW
        assert unconfirmed.undamaged_confirmed is False
        with pytest.raises(GovernanceViolationError, match="Zero detections do not establish"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, unconfirmed)

        # Explicit human confirmation closes review cleanly
        confirmed = review_svc.submit_review_decisions(
            session.session_id,
            confirm_undamaged=True,
            reviewer_id="appraiser_clean_check",
        )
        assert confirmed.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert confirmed.assessment_state is AssessmentStateEnum.ZERO_DETECTIONS_LOGGED
        assert confirmed.undamaged_confirmed is True
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, confirmed)
        assert audit_log.ready_for_downstream_appraisal is True

    def test_all_detections_rejected_completes_as_all_defects_rejected(self):
        img = _make_uploaded_image("gloss.png", VehicleView.REAR)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.SCRATCH, 0.35),)}
        )
        batch = session.detection_batch
        assert batch is not None
        d1 = batch.detections[0]

        res = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d1.detection_id,
                    action=ReviewActionEnum.REJECTED,
                    audit_reason="Cloud reflection on bumper",
                )
            ],
        )
        assert res.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert res.assessment_state is AssessmentStateEnum.ALL_DEFECTS_REJECTED
        assert res.confirmed_defects == ()
        assert res.rejected_detections_count == 1
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, res)
        assert audit_log.governance_compliant is True

    def test_manual_defects_supported_for_unavailable_perception_or_missed_damage(self):
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        session = review_svc.create_session(
            detection_batch=None,
            images=(),
            perception_available=False,
            pricing_response=pricing,
        )
        assert session.assessment_state is AssessmentStateEnum.PERCEPTION_UNAVAILABLE

        manual = ConfirmedDefect(
            damage_class=CarDDDamageClass.LAMP_BROKEN,
            severity=DefectSeverityEnum.MODERATE,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            vehicle_view=VehicleView.REAR,
            confirmed_by="appraiser_manual",
            notes="Left taillamp lens cracked during walkaround",
        )
        res = review_svc.submit_review_decisions(
            session.session_id,
            manual_defects=[manual],
            reviewer_id="appraiser_manual",
        )
        assert res.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert res.assessment_state is AssessmentStateEnum.DEFECTS_CONFIRMED
        assert res.manual_defects_count == 1
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(
            pricing,
            None,
            res,
            perception_available=False,
        )
        assert audit_log.ready_for_downstream_appraisal is True

    def test_duplicate_uploaded_images_warn_without_dropping_cross_view_detections(self):
        shared_bytes = _make_png_bytes((90, 90, 90))
        img_front = _make_uploaded_image("v1.png", VehicleView.FRONT, raw_bytes=shared_bytes)
        img_side = _make_uploaded_image("v2.png", VehicleView.SIDE_LEFT, raw_bytes=shared_bytes)

        review_svc = HumanReviewService()
        pricing = _sample_pricing_response()
        session = _start_ordered_session(
            review_svc,
            pricing,
            [img_front, img_side],
            {
                img_front.image_id: (_pred(CarDDDamageClass.SCRATCH, 0.75),),
                img_side.image_id: (_pred(CarDDDamageClass.SCRATCH, 0.72),),
            },
        )
        batch = session.detection_batch
        assert batch is not None
        d_front, d_side = batch.detections

        # Duplicate upload SHA-256 notice emitted, yet both image records and detections preserved
        assert len(session.duplicate_image_notices) == 1
        assert session.duplicate_image_notices[0].sha256_hash == img_front.sha256_hash
        assert len(session.uploaded_images) == 2
        assert len(session.pending_detection_ids) == 2

        # Cross-view detections remain separate when confirmed
        res = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d_front.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                ),
                HumanReviewDecision(
                    detection_id=d_side.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                ),
            ],
        )
        assert len(res.confirmed_defects) == 2
        assert [d.vehicle_view for d in res.confirmed_defects] == [
            VehicleView.FRONT,
            VehicleView.SIDE_LEFT,
        ]

    def test_append_only_audit_history_and_unknown_detection_errors(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        with pytest.raises(ReviewSessionNotFoundError):
            review_svc.get_session("missing-session")

        session = _start_ordered_session(
            review_svc,
            _sample_pricing_response(),
            [img],
            {img.image_id: (_pred(CarDDDamageClass.DENT, 0.77),)},
        )
        assert session.detection_batch is not None
        d1 = session.detection_batch.detections[0]

        with pytest.raises(UnknownDetectionError):
            review_svc.submit_review_decisions(
                session.session_id,
                decisions=[
                    HumanReviewDecision(
                        detection_id="unknown-det-999",
                        action=ReviewActionEnum.CONFIRMED,
                    )
                ],
            )

        # Round 1: confirm as minor
        t1 = datetime(2026, 11, 27, 9, 0, 0, tzinfo=timezone.utc)
        review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d1.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                    reviewer_id="appraiser_1",
                    reviewed_at=t1,
                )
            ],
        )

        # Round 2: re-review and reject; history must retain both decisions chronologically
        t2 = datetime(2026, 11, 27, 9, 5, 0, tzinfo=timezone.utc)
        res2 = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d1.detection_id,
                    action=ReviewActionEnum.REJECTED,
                    audit_reason="Confirmed shadow artifact on second look",
                    reviewer_id="senior_appraiser",
                    reviewed_at=t2,
                )
            ],
        )
        updated_session = review_svc.get_session(session.session_id)
        assert len(updated_session.decisions_history) == 2
        assert len(updated_session.latest_decisions) == 1
        assert updated_session.latest_decisions[0].action is ReviewActionEnum.REJECTED
        assert res2.confirmed_defects == ()
        event_types = [entry.event_type for entry in res2.audit_history]
        assert event_types == [
            "SESSION_CREATED",
            "PRICING_BASELINE_CAPTURED",
            "DECISION_CONFIRMED",
            "DECISION_REJECTED",
        ]


class TestGovernanceBypassPrevention:
    """Tests that GovernanceService blocks tampered, spoofed, or invariant-violating payloads."""

    def test_pricing_invariance_violation_is_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        original_pricing = _sample_pricing_response(base_price=469292.63)

        session = _start_ordered_session(review_svc, original_pricing, [img], {})
        batch = session.detection_batch
        res = review_svc.submit_review_decisions(session.session_id, confirm_undamaged=True)
        altered_pricing = _sample_pricing_response(base_price=400000.00)

        with pytest.raises(GovernanceViolationError, match="Base price invariance violated"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing_response=altered_pricing,
                detection_batch=batch,
                review_result=res,
            )

    def test_spoofed_confirmed_defect_for_rejected_detection_is_blocked(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()
        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.SCRATCH, 0.70),)}
        )
        batch = session.detection_batch
        assert batch is not None
        d1 = batch.detections[0]
        baseline = session.pricing_baseline
        assert baseline is not None

        rejected_decision = HumanReviewDecision(
            detection_id=d1.detection_id,
            action=ReviewActionEnum.REJECTED,
            audit_reason="False positive",
        )
        spoofed_defect = ConfirmedDefect(
            damage_class=CarDDDamageClass.SCRATCH,
            severity=DefectSeverityEnum.SEVERE,
            source=DefectSourceEnum.YOLO_CONFIRMED,
            detection_reference=d1.detection_id,
            image_id=img.image_id,
            vehicle_view=img.vehicle_view,
        )
        forged_result = HumanReviewResult(
            session_id=session.session_id,
            review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            perception_available=True,
            pricing_baseline=baseline,
            raw_detections_count=1,
            pending_review_count=0,
            pending_detection_ids=(),
            confirmed_yolo_defects_count=1,
            rejected_detections_count=1,
            manual_defects_count=0,
            confirmed_defects=(spoofed_defect,),
            decisions_applied=(rejected_decision,),
        )

        with pytest.raises(GovernanceViolationError, match="not explicitly CONFIRMED or MODIFIED"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing, batch, forged_result, pricing_baseline=baseline
            )

    def test_manual_defect_with_yolo_source_cannot_bypass_via_submit(self):
        review_svc = HumanReviewService()
        session = review_svc.create_session(detection_batch=None, images=())

        fake_manual = ConfirmedDefect(
            damage_class=CarDDDamageClass.DENT,
            severity=DefectSeverityEnum.MINOR,
            source=DefectSourceEnum.YOLO_CONFIRMED,
            detection_reference="fake-ref",
        )
        with pytest.raises(InvalidReviewDecisionError, match="human_manual_entry"):
            review_svc.submit_review_decisions(
                session.session_id,
                manual_defects=[fake_manual],
            )

    def test_end_to_end_pricing_perception_review_governance_flow(self, pricing_service):
        spec = {
            "brand": "Maruti",
            "model": "Swift",
            "vehicle_age": 5,
            "km_driven": 45000,
            "seller_type": "Individual",
            "fuel_type": "Petrol",
            "transmission_type": "Manual",
        }
        pricing_resp = pricing_service.predict_base_price(spec)
        baseline_price = pricing_resp.predicted_base_price

        img = _make_uploaded_image("swift_front.png", VehicleView.FRONT)
        damage_svc = _make_stub_damage_service(
            {img.image_id: (_pred(CarDDDamageClass.SCRATCH, 0.72),)}
        )

        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        session = review_svc.create_session_with_perception(
            damage_service=damage_svc,
            images=[img],
            pricing_response=pricing_resp,
        )
        perception_batch = session.detection_batch
        assert perception_batch is not None
        det_id = perception_batch.detections[0].detection_id

        # Test MODIFIED with severity-only change (preserves original class 'scratch')
        review_res = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=det_id,
                    action=ReviewActionEnum.MODIFIED,
                    severity=DefectSeverityEnum.MODERATE,
                    reviewer_id="appraiser_lead",
                )
            ],
        )

        assert review_res.confirmed_defects[0].damage_class is CarDDDamageClass.SCRATCH
        assert review_res.confirmed_defects[0].severity is DefectSeverityEnum.MODERATE
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(
            pricing_response=pricing_resp,
            detection_batch=perception_batch,
            review_result=review_res,
            baseline_price_before_review=baseline_price,
        )
        assert audit_log.governance_compliant is True
        assert audit_log.base_price_inr == baseline_price


class TestGate7BHardenedInvarianceAndProvenance:
    """Focused tests for Gate 7B pricing baseline invariance and full YOLO provenance."""

    def test_missing_pricing_baseline_fails_invariance_verification(self):
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        # Valid no-perception session without pricing -> pricing_baseline is None
        session = review_svc.create_session(
            detection_batch=None,
            images=(),
            perception_available=False,
        )
        res = review_svc.submit_review_decisions(session.session_id, confirm_undamaged=True)

        audit_no_baseline = gov_svc.audit_review_gate(
            pricing, None, res, perception_available=False
        )
        assert audit_no_baseline.governance_compliant is False
        assert audit_no_baseline.base_price_invariant_verified is False
        assert "TIER1_BASE_PRICE_INVARIANCE_VERIFIED" not in audit_no_baseline.checks_passed

        # Even a bare caller float without a PricingBaselineSnapshot must fail
        audit_bare_float = gov_svc.audit_review_gate(
            pricing,
            None,
            res,
            perception_available=False,
            baseline_price_before_review=pricing.predicted_base_price,
        )
        assert audit_bare_float.governance_compliant is False
        assert audit_bare_float.base_price_invariant_verified is False
        with pytest.raises(GovernanceViolationError, match="PricingBaselineSnapshot"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing,
                None,
                res,
                perception_available=False,
                baseline_price_before_review=pricing.predicted_base_price,
            )

    def test_in_place_mutated_predicted_base_price_fails_verification(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response(base_price=469292.63)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(review_svc, pricing, [img], {})
        batch = session.detection_batch
        res = review_svc.submit_review_decisions(session.session_id, confirm_undamaged=True)

        # Mutate PricingResponse in-place after review baseline was sealed
        pricing.predicted_base_price = 415000.00
        with pytest.raises(GovernanceViolationError, match="inconsistent|invariance violated"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, res)

    def test_inconsistent_log_prediction_and_predicted_base_price_fails(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        bad_pricing = _sample_pricing_response(base_price=469292.63)
        bad_pricing.log_prediction = 10.5  # expm1(10.5) ≈ 36,314 != 469,292.63

        with pytest.raises(ValueError, match="inconsistent"):
            capture_pricing_baseline(bad_pricing)

        with pytest.raises(InvalidReviewDecisionError, match="inconsistent"):
            review_svc.create_session(
                detection_batch=None,
                images=(),
                perception_available=False,
                pricing_response=bad_pricing,
            )

        good_pricing = _sample_pricing_response(base_price=469292.63)
        session = _start_ordered_session(review_svc, good_pricing, [img], {})
        batch = session.detection_batch
        res = review_svc.submit_review_decisions(session.session_id, confirm_undamaged=True)

        good_pricing.log_prediction = 12.0  # Inconsistent with predicted_base_price
        with pytest.raises(GovernanceViolationError, match="inconsistent"):
            gov_svc.assert_ready_for_downstream_appraisal(good_pricing, batch, res)

    def _forged_setup(self, override_defect: ConfirmedDefect):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()
        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)}
        )
        batch = session.detection_batch
        assert batch is not None
        d1 = batch.detections[0]
        baseline = session.pricing_baseline
        assert baseline is not None
        decision = HumanReviewDecision(
            detection_id=d1.detection_id,
            action=ReviewActionEnum.CONFIRMED,
            severity=DefectSeverityEnum.MINOR,
        )
        forged_result = HumanReviewResult(
            session_id="forged-session",
            review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            perception_available=True,
            pricing_baseline=baseline,
            raw_detections_count=1,
            pending_review_count=0,
            pending_detection_ids=(),
            confirmed_yolo_defects_count=1,
            rejected_detections_count=0,
            manual_defects_count=0,
            confirmed_defects=(override_defect,),
            decisions_applied=(decision,),
        )
        return gov_svc, pricing, batch, d1, baseline, forged_result

    def test_unknown_yolo_detection_reference_blocked(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        fake_defect = ConfirmedDefect(
            damage_class=CarDDDamageClass.DENT,
            severity=DefectSeverityEnum.MINOR,
            source=DefectSourceEnum.YOLO_CONFIRMED,
            detection_reference="non-existent-det-id",
            image_id=img.image_id,
            vehicle_view=img.vehicle_view,
        )
        gov_svc, pricing, batch, _, baseline, forged = self._forged_setup(fake_defect)
        with pytest.raises(GovernanceViolationError, match="unknown detection"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing, batch, forged, pricing_baseline=baseline
            )

    def test_mismatched_yolo_damage_class_blocked(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()
        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)}
        )
        batch = session.detection_batch
        assert batch is not None
        d1 = batch.detections[0]
        baseline = session.pricing_baseline
        decision = HumanReviewDecision(
            detection_id=d1.detection_id,
            action=ReviewActionEnum.CONFIRMED,
            severity=DefectSeverityEnum.MINOR,
        )
        bad_defect = ConfirmedDefect(
            damage_class=CarDDDamageClass.GLASS_SHATTER,  # mismatches DENT
            severity=DefectSeverityEnum.MINOR,
            source=DefectSourceEnum.YOLO_CONFIRMED,
            detection_reference=d1.detection_id,
            image_id=img.image_id,
            vehicle_view=img.vehicle_view,
        )
        forged = HumanReviewResult(
            session_id="forged",
            review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            perception_available=True,
            pricing_baseline=baseline,
            raw_detections_count=1,
            pending_review_count=0,
            confirmed_yolo_defects_count=1,
            rejected_detections_count=0,
            manual_defects_count=0,
            confirmed_defects=(bad_defect,),
            decisions_applied=(decision,),
        )
        with pytest.raises(GovernanceViolationError, match="does not match reviewed class"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing, batch, forged, pricing_baseline=baseline
            )

    def test_tampered_yolo_severity_blocked(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()
        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)}
        )
        batch = session.detection_batch
        assert batch is not None
        d1 = batch.detections[0]
        baseline = session.pricing_baseline
        decision = HumanReviewDecision(
            detection_id=d1.detection_id,
            action=ReviewActionEnum.CONFIRMED,
            severity=DefectSeverityEnum.MINOR,
        )
        tampered_defect = ConfirmedDefect(
            damage_class=CarDDDamageClass.DENT,
            severity=DefectSeverityEnum.SEVERE,  # tampered from MINOR -> SEVERE
            source=DefectSourceEnum.YOLO_CONFIRMED,
            detection_reference=d1.detection_id,
            image_id=img.image_id,
            vehicle_view=img.vehicle_view,
        )
        forged = HumanReviewResult(
            session_id="forged",
            review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            perception_available=True,
            pricing_baseline=baseline,
            raw_detections_count=1,
            pending_review_count=0,
            confirmed_yolo_defects_count=1,
            rejected_detections_count=0,
            manual_defects_count=0,
            confirmed_defects=(tampered_defect,),
            decisions_applied=(decision,),
        )
        with pytest.raises(GovernanceViolationError, match="does not match audited severity"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing, batch, forged, pricing_baseline=baseline
            )

    def test_tampered_image_id_and_vehicle_view_blocked(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()
        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)}
        )
        batch = session.detection_batch
        assert batch is not None
        d1 = batch.detections[0]
        baseline = session.pricing_baseline
        decision = HumanReviewDecision(
            detection_id=d1.detection_id,
            action=ReviewActionEnum.CONFIRMED,
            severity=DefectSeverityEnum.MINOR,
        )

        for field_kwargs, expected_msg in [
            ({"image_id": "tampered-img-id", "vehicle_view": img.vehicle_view}, "image_id"),
            ({"image_id": img.image_id, "vehicle_view": VehicleView.REAR}, "vehicle_view"),
        ]:
            tampered_defect = ConfirmedDefect(
                damage_class=CarDDDamageClass.DENT,
                severity=DefectSeverityEnum.MINOR,
                source=DefectSourceEnum.YOLO_CONFIRMED,
                detection_reference=d1.detection_id,
                **field_kwargs,
            )
            forged = HumanReviewResult(
                session_id="forged",
                review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
                assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
                perception_available=True,
                pricing_baseline=baseline,
                raw_detections_count=1,
                pending_review_count=0,
                confirmed_yolo_defects_count=1,
                rejected_detections_count=0,
                manual_defects_count=0,
                confirmed_defects=(tampered_defect,),
                decisions_applied=(decision,),
            )
            with pytest.raises(GovernanceViolationError, match=expected_msg):
                gov_svc.assert_ready_for_downstream_appraisal(
                    pricing, batch, forged, pricing_baseline=baseline
                )

    def test_manual_defect_with_spoofed_detection_reference_rejected(self):
        with pytest.raises(ValidationError, match="must not set detection_reference"):
            ConfirmedDefect(
                damage_class=CarDDDamageClass.SCRATCH,
                severity=DefectSeverityEnum.MINOR,
                source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
                detection_reference="spoofed-det-id",
            )

        # Even if model validation is bypassed via model_construct, GovernanceService catches it
        spoofed_manual = ConfirmedDefect.model_construct(
            defect_id="man-1",
            damage_class=CarDDDamageClass.SCRATCH,
            severity=DefectSeverityEnum.MINOR,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            detection_reference="spoofed-det-id",
            image_id=None,
            vehicle_view=VehicleView.UNSPECIFIED,
            confirmed_by="appraiser",
            confirmed_at=datetime.now(timezone.utc),
            notes=None,
        )
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        baseline = capture_pricing_baseline(pricing)
        forged = HumanReviewResult.model_construct(
            session_id="forged",
            review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            perception_available=True,
            pricing_baseline=baseline,
            raw_detections_count=0,
            pending_review_count=0,
            pending_detection_ids=(),
            confirmed_yolo_defects_count=0,
            rejected_detections_count=0,
            manual_defects_count=1,
            confirmed_defects=(spoofed_manual,),
            decisions_applied=(),
            duplicate_image_notices=(),
            undamaged_confirmed=False,
            undamaged_confirmed_by=None,
            undamaged_confirmed_at=None,
            audit_history=(),
        )
        with pytest.raises(GovernanceViolationError, match="must not carry detection_reference"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing, None, forged, pricing_baseline=baseline
            )

    def test_duplicate_detection_ids_in_single_submission_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        session = _start_ordered_session(
            review_svc,
            _sample_pricing_response(),
            [img],
            {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)},
        )
        assert session.detection_batch is not None
        d1 = session.detection_batch.detections[0]

        with pytest.raises(InvalidReviewDecisionError, match="Duplicate decision"):
            review_svc.submit_review_decisions(
                session.session_id,
                decisions=[
                    HumanReviewDecision(
                        detection_id=d1.detection_id,
                        action=ReviewActionEnum.CONFIRMED,
                        severity=DefectSeverityEnum.MINOR,
                    ),
                    HumanReviewDecision(
                        detection_id=d1.detection_id,
                        action=ReviewActionEnum.REJECTED,
                        audit_reason="Conflicting duplicate",
                    ),
                ],
            )

    def test_manual_defect_entry_with_no_images_provided(self):
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(review_svc, pricing, [], {})
        assert session.assessment_state is AssessmentStateEnum.NO_IMAGES_PROVIDED

        manual = ConfirmedDefect(
            damage_class=CarDDDamageClass.DENT,
            severity=DefectSeverityEnum.MODERATE,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            vehicle_view=VehicleView.SIDE_RIGHT,
            notes="Walkaround dent noted without photos",
        )
        res = review_svc.submit_review_decisions(session.session_id, manual_defects=[manual])
        assert res.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert res.assessment_state is AssessmentStateEnum.DEFECTS_CONFIRMED
        assert res.manual_defects_count == 1
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(
            pricing, session.detection_batch, res
        )
        assert audit_log.ready_for_downstream_appraisal is True

    def test_manual_defect_entry_with_zero_detections_logged(self):
        img = _make_uploaded_image("clean.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(review_svc, pricing, [img], {})
        assert session.assessment_state is AssessmentStateEnum.ZERO_DETECTIONS_LOGGED

        missed_scratch = ConfirmedDefect(
            damage_class=CarDDDamageClass.SCRATCH,
            severity=DefectSeverityEnum.MINOR,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            image_id=img.image_id,
            vehicle_view=VehicleView.FRONT,
            notes="Fine hairline scratch missed by YOLO",
        )
        res = review_svc.submit_review_decisions(
            session.session_id, manual_defects=[missed_scratch]
        )
        assert res.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert res.assessment_state is AssessmentStateEnum.DEFECTS_CONFIRMED
        assert res.manual_defects_count == 1
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(
            pricing, session.detection_batch, res
        )
        assert audit_log.ready_for_downstream_appraisal is True

    def test_manual_defect_alongside_modified_yolo_candidate_passes(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(
            review_svc,
            pricing,
            [img],
            {img.image_id: (_pred(CarDDDamageClass.SCRATCH, 0.65),)},
        )
        assert session.detection_batch is not None
        d1 = session.detection_batch.detections[0]
        mod_decision = HumanReviewDecision(
            detection_id=d1.detection_id,
            action=ReviewActionEnum.MODIFIED,
            modified_damage_class=CarDDDamageClass.CRACK,
            severity=DefectSeverityEnum.SEVERE,
            audit_reason="Reclassified scratch to severe crack",
            reviewer_id="appraiser_senior",
        )
        manual = ConfirmedDefect(
            damage_class=CarDDDamageClass.TIRE_FLAT,
            severity=DefectSeverityEnum.MINOR,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            vehicle_view=VehicleView.SIDE_LEFT,
            confirmed_by="appraiser_senior",
            notes="Low tire pressure observed",
        )
        res = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[mod_decision],
            manual_defects=[manual],
            reviewer_id="appraiser_senior",
        )
        assert res.review_status is HumanReviewStatusEnum.REVIEW_COMPLETED
        assert res.confirmed_yolo_defects_count == 1
        assert res.manual_defects_count == 1
        audit_log = gov_svc.assert_ready_for_downstream_appraisal(
            pricing, session.detection_batch, res
        )
        assert audit_log.governance_compliant is True
        assert audit_log.confirmed_defects_count == 2


class TestTrustedLifecycleAndSessionCustody:
    """Adversarial negative and positive tests for ordered custody and anti-fabrication."""

    def test_late_two_step_capture_and_external_detection_batch_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        damage_svc = _make_stub_damage_service(
            {img.image_id: (_pred(CarDDDamageClass.DENT, 0.88),)}
        )
        review_svc = HumanReviewService()

        # Step 1: Run detect_defects() first
        batch_with_det = damage_svc.detect_defects([img])
        batch_zero = _make_stub_damage_service({}).detect_defects([img])
        batch_empty = _make_stub_damage_service({}).detect_defects([])

        # Step 2: Capture baseline afterward
        late_baseline = capture_pricing_baseline(pricing)

        # Step 3: Attempting create_session(detection_batch=..., pricing_baseline=...) must fail
        for ext_batch, imgs in (
            (batch_with_det, [img]),
            (batch_zero, [img]),
            (batch_empty, ()),
        ):
            with pytest.raises(GovernanceViolationError, match="create_session_with_perception"):
                review_svc.create_session(
                    detection_batch=ext_batch,
                    images=imgs,
                    pricing_response=pricing,
                    pricing_baseline=late_baseline,
                )

    def test_directly_fabricated_and_untrusted_results_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        other_review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.CRACK, 0.79),)}
        )
        batch = session.detection_batch
        assert batch is not None
        det = batch.detections[0]
        sealed_baseline = session.pricing_baseline
        assert sealed_baseline is not None

        # A) Directly constructed HumanReviewResult with arbitrary session_id fails
        forged_unknown = HumanReviewResult(
            session_id="fabricated-session-id",
            review_status=HumanReviewStatusEnum.REVIEW_COMPLETED,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            perception_available=True,
            pricing_baseline=capture_pricing_baseline(pricing),
            raw_detections_count=1,
            pending_review_count=0,
            confirmed_yolo_defects_count=1,
            rejected_detections_count=0,
            manual_defects_count=0,
            confirmed_defects=(
                ConfirmedDefect(
                    damage_class=CarDDDamageClass.CRACK,
                    severity=DefectSeverityEnum.MINOR,
                    source=DefectSourceEnum.YOLO_CONFIRMED,
                    detection_reference=det.detection_id,
                    image_id=img.image_id,
                    vehicle_view=img.vehicle_view,
                ),
            ),
            decisions_applied=(
                HumanReviewDecision(
                    detection_id=det.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                ),
            ),
        )
        with pytest.raises(GovernanceViolationError, match="was not issued by this HumanReviewService"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, forged_unknown)

        # B) Directly constructed HumanReviewResult borrowing the REAL active session_id before review fails
        forged_real_sid = forged_unknown.model_copy(
            update={"session_id": session.session_id, "pricing_baseline": sealed_baseline}
        )
        with pytest.raises(GovernanceViolationError, match="has no service-issued review submission"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, forged_real_sid)

    def test_unbound_governance_and_cross_service_session_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        other_review_svc = HumanReviewService()

        session = _start_ordered_session(
            review_svc, pricing, [img], {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)}
        )
        batch = session.detection_batch
        assert batch is not None
        det = batch.detections[0]

        valid_res = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=det.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                )
            ],
        )
        # GovernanceService without a trusted HumanReviewService custody reference fails
        with pytest.raises(GovernanceViolationError, match="Missing trusted HumanReviewService"):
            GovernanceService().assert_ready_for_downstream_appraisal(pricing, batch, valid_res)

        # Result verified against a different HumanReviewService instance fails
        with pytest.raises(GovernanceViolationError, match="was not issued by this HumanReviewService"):
            GovernanceService(review_service=other_review_svc).assert_ready_for_downstream_appraisal(
                pricing, batch, valid_res
            )

    def test_copied_and_altered_session_results_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(
            review_svc,
            pricing,
            [img],
            {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)},
        )
        batch = session.detection_batch
        assert batch is not None
        det = batch.detections[0]

        res_round1 = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=det.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                )
            ],
        )

        # Copied/altered result (mutated confirmed defect severity via model_copy) fails custody
        altered_defect = res_round1.confirmed_defects[0].model_copy(
            update={"severity": DefectSeverityEnum.SEVERE}
        )
        copied_altered = res_round1.model_copy(update={"confirmed_defects": (altered_defect,)})
        with pytest.raises(GovernanceViolationError, match="current service-held custody object"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, copied_altered)

        # Copied/swapped detection_batch passed to governance fails custody
        forged_empty_batch = DamageDetectionBatch(
            status=batch.status,
            image_results=batch.image_results,
            detections=(),
        )
        with pytest.raises(GovernanceViolationError, match="Submitted detection_batch does not match"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, forged_empty_batch, res_round1)

    def test_equal_valued_model_copy_and_reconstructed_result_rejected(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(
            review_svc,
            pricing,
            [img],
            {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)},
        )
        batch = session.detection_batch
        assert batch is not None
        det = batch.detections[0]

        valid_res = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=det.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                )
            ],
        )

        # 1. Exact equal-valued shallow/deep model_copy() must be rejected by object identity check
        copied_equal = valid_res.model_copy()
        assert copied_equal == valid_res
        assert copied_equal is not valid_res
        with pytest.raises(GovernanceViolationError, match="Untrusted, copied, or stale"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, copied_equal)

        # 2. Newly reconstructed HumanReviewResult with identical field values must be rejected
        reconstructed_equal = HumanReviewResult(
            session_id=valid_res.session_id,
            review_status=valid_res.review_status,
            assessment_state=valid_res.assessment_state,
            perception_available=valid_res.perception_available,
            pricing_baseline=valid_res.pricing_baseline,
            raw_detections_count=valid_res.raw_detections_count,
            pending_review_count=valid_res.pending_review_count,
            pending_detection_ids=valid_res.pending_detection_ids,
            confirmed_yolo_defects_count=valid_res.confirmed_yolo_defects_count,
            rejected_detections_count=valid_res.rejected_detections_count,
            manual_defects_count=valid_res.manual_defects_count,
            confirmed_defects=valid_res.confirmed_defects,
            decisions_applied=valid_res.decisions_applied,
            duplicate_image_notices=valid_res.duplicate_image_notices,
            undamaged_confirmed=valid_res.undamaged_confirmed,
            undamaged_confirmed_by=valid_res.undamaged_confirmed_by,
            undamaged_confirmed_at=valid_res.undamaged_confirmed_at,
            audit_history=valid_res.audit_history,
        )
        assert reconstructed_equal == valid_res
        assert reconstructed_equal is not valid_res
        with pytest.raises(GovernanceViolationError, match="Untrusted, copied, or stale"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, reconstructed_equal)

        # 3. Custody retains the exact current result instance until the next valid submission
        audit_exact = gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, valid_res)
        assert audit_exact.governance_compliant is True
        assert "TRUSTED_LIFECYCLE_CUSTODY_VERIFIED" in audit_exact.checks_passed

    def test_governance_accepts_only_trusted_session_current_result(self):
        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        pricing = _sample_pricing_response()
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = _start_ordered_session(
            review_svc,
            pricing,
            [img],
            {img.image_id: (_pred(CarDDDamageClass.DENT, 0.85),)},
        )
        batch = session.detection_batch
        assert batch is not None
        det = batch.detections[0]

        # Round 1 submission -> valid at revision 1
        res_round1 = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=det.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                )
            ],
        )

        # Round 2 submission supersedes Round 1 -> Governance accepts ONLY current res_round2!
        res_round2 = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=det.detection_id,
                    action=ReviewActionEnum.MODIFIED,
                    modified_damage_class=CarDDDamageClass.SCRATCH,
                    severity=DefectSeverityEnum.MODERATE,
                    audit_reason="Reclassified after closer inspection",
                )
            ],
        )

        with pytest.raises(GovernanceViolationError, match="Untrusted, copied, or stale"):
            gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, res_round1)

        audit_current = gov_svc.assert_ready_for_downstream_appraisal(pricing, batch, res_round2)
        assert audit_current.governance_compliant is True
        assert "TRUSTED_LIFECYCLE_CUSTODY_VERIFIED" in audit_current.checks_passed
        assert "TIER1_BASE_PRICE_INVARIANCE_VERIFIED" in audit_current.checks_passed

    def test_valid_ordered_workflow_and_snapshot_preservation_across_submissions(self):
        events: list[str] = []
        pricing = _sample_pricing_response()

        class RecordingAdapter:
            model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
            class_names = EXPECTED_CARDD_CLASSES

            def predict(self, image, confidence_threshold, config):
                events.append("perception_called")
                return ImageInferenceResult(
                    image_id=image.image_id,
                    model_identifier=self.model_identifier,
                    inference_time_ms=4.0,
                    predictions=(
                        _pred(CarDDDamageClass.DENT, 0.85, (0.1, 0.1, 0.4, 0.4)),
                        _pred(CarDDDamageClass.SCRATCH, 0.65, (0.5, 0.5, 0.8, 0.8)),
                    ),
                )

        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        damage_svc = DamageDetectionService(RecordingAdapter())
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        session = review_svc.create_session_with_perception(
            damage_service=damage_svc,
            images=[img],
            pricing_response=pricing,
        )
        assert events == ["perception_called"]
        pre_baseline = session.pricing_baseline
        assert pre_baseline is not None
        assert session.detection_batch is not None
        d1, d2 = session.detection_batch.detections

        partial = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d1.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MINOR,
                )
            ],
        )
        assert partial.pricing_baseline == pre_baseline

        completed = review_svc.submit_review_decisions(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d2.detection_id,
                    action=ReviewActionEnum.REJECTED,
                    audit_reason="Road grime",
                )
            ],
        )
        assert completed.pricing_baseline == pre_baseline
        audit = gov_svc.assert_ready_for_downstream_appraisal(
            pricing_response=pricing,
            detection_batch=session.detection_batch,
            review_result=completed,
        )
        assert audit.governance_compliant is True
        assert audit.base_price_invariant_verified is True

    def test_changed_pricing_response_rejected_during_perception_and_after(self):
        pricing = _sample_pricing_response(base_price=469292.63)

        class MutatingAdapter:
            model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
            class_names = EXPECTED_CARDD_CLASSES

            def predict(self, image, confidence_threshold, config):
                new_price = 525000.00
                pricing.predicted_base_price = new_price
                pricing.log_prediction = round(math.log1p(new_price), 6)
                return ImageInferenceResult(
                    image_id=image.image_id,
                    model_identifier=self.model_identifier,
                    inference_time_ms=4.0,
                    predictions=(),
                )

        img = _make_uploaded_image("front.png", VehicleView.FRONT)
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)

        # Consistent paired mutation during perception is caught before session issuance
        with pytest.raises(GovernanceViolationError, match="altered during perception"):
            review_svc.create_session_with_perception(
                damage_service=DamageDetectionService(MutatingAdapter()),
                images=[img],
                pricing_response=pricing,
            )

        # Mutation AFTER baseline capture (consistent price+log OR features_used) is caught by governance
        clean_pricing = _sample_pricing_response(base_price=469292.63)
        session = _start_ordered_session(review_svc, clean_pricing, [img], {})
        batch = session.detection_batch
        res = review_svc.submit_review_decisions(session.session_id, confirm_undamaged=True)

        tampered_consistent = _sample_pricing_response(base_price=469292.63)
        tampered_consistent.predicted_base_price = 550000.00
        tampered_consistent.log_prediction = round(math.log1p(550000.00), 6)
        with pytest.raises(GovernanceViolationError, match="Base price invariance violated"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing_response=tampered_consistent,
                detection_batch=batch,
                review_result=res,
            )

        feature_mutated = _sample_pricing_response(base_price=469292.63)
        feature_mutated.features_used["km_driven"] = 12000
        with pytest.raises(GovernanceViolationError, match="features_used changed"):
            gov_svc.assert_ready_for_downstream_appraisal(
                pricing_response=feature_mutated,
                detection_batch=batch,
                review_result=res,
            )

    def test_no_perception_and_manual_only_workflows_still_pass(self):
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing = _sample_pricing_response()

        # Case 1: PERCEPTION_UNAVAILABLE via create_session_with_perception
        s1 = review_svc.create_session_with_perception(
            damage_service=None,
            images=(),
            pricing_response=pricing,
            perception_available=False,
        )
        assert s1.assessment_state is AssessmentStateEnum.PERCEPTION_UNAVAILABLE
        manual = ConfirmedDefect(
            damage_class=CarDDDamageClass.DENT,
            severity=DefectSeverityEnum.MODERATE,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            vehicle_view=VehicleView.REAR,
            notes="Walkaround rear bumper dent without images",
        )
        r1 = review_svc.submit_review_decisions(s1.session_id, manual_defects=[manual])
        a1 = gov_svc.assert_ready_for_downstream_appraisal(
            pricing, None, r1, perception_available=False
        )
        assert a1.ready_for_downstream_appraisal is True

        # Case 2: NO_IMAGES_PROVIDED manual-only via create_session(detection_batch=None)
        s2 = review_svc.create_session(
            detection_batch=None,
            images=(),
            perception_available=True,
            pricing_response=pricing,
        )
        assert s2.assessment_state is AssessmentStateEnum.NO_IMAGES_PROVIDED
        r2 = review_svc.submit_review_decisions(s2.session_id, confirm_undamaged=True)
        a2 = gov_svc.assert_ready_for_downstream_appraisal(
            pricing, None, r2, perception_available=True
        )
        assert a2.ready_for_downstream_appraisal is True
