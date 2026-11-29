"""Focused offline tests for Phase 8 RepairEstimation, Gemini, and Appraisal services."""

from __future__ import annotations

import json
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image
from pydantic import ValidationError

from appraisal_schemas import (
    FinalAppraisalReport,
    GeminiExplanationStatusEnum,
    IndicativeValuationRange,
    RepairEstimate,
    RepairEstimateStatusEnum,
)
from appraisal_service import AppraisalService
from damage_schemas import (
    EXPECTED_CARDD_CLASSES,
    CarDDDamageClass,
    ImageInferenceResult,
    VehicleView,
)
from damage_service import DamageDetectionService
from gemini_service import GeminiExplanationService
from image_validation import validate_uploaded_image
from repair_service import RepairEstimationService
from review_exceptions import (
    GovernanceViolationError,
    ReviewSessionNotFoundError,
    UnreviewedDetectionsPendingError,
)
from review_schemas import (
    AssessmentStateEnum,
    ConfirmedDefect,
    DefectSeverityEnum,
    DefectSourceEnum,
    HumanReviewDecision,
    HumanReviewStatusEnum,
    ReviewActionEnum,
)
from yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER


def _make_png_bytes(color: tuple[int, int, int] = (30, 60, 90)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 48), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_image(name: str = "front.png", view: VehicleView = VehicleView.FRONT):
    return validate_uploaded_image(
        image_bytes=_make_png_bytes(),
        file_name=name,
        vehicle_view=view,
        mime_type="image/png",
    )


def _swift_spec() -> dict:
    return {
        "brand": "Maruti",
        "model": "Swift",
        "vehicle_age": 5,
        "km_driven": 45000,
        "seller_type": "Individual",
        "fuel_type": "Petrol",
        "transmission_type": "Manual",
    }


def _make_damage_service(preds_by_image_id: dict | None = None) -> DamageDetectionService:
    preds = preds_by_image_id or {}

    class StubAdapter:
        model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
        class_names = EXPECTED_CARDD_CLASSES

        def predict(self, image, confidence_threshold, config):
            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=4.5,
                predictions=preds.get(image.image_id, ()),
            )

    return DamageDetectionService(StubAdapter())


class TestRepairEstimationServiceStrictGovernance:
    """Tests strict Zero-Fabrication mode on Tier 3 repair estimation."""

    def test_schema_blocks_nonzero_totals_when_unavailable_or_skipped(self):
        with pytest.raises(ValidationError, match="Zero-Fabrication Mandate"):
            RepairEstimate(
                status=RepairEstimateStatusEnum.UNAVAILABLE,
                total_repair_min=1000.0,
                total_repair_max=2000.0,
                provenance_note="Invalid",
            )
        with pytest.raises(ValidationError, match="None"):
            IndicativeValuationRange(
                base_price_inr=500000.0,
                min_adjusted_price_inr=490000.0,
                max_adjusted_price_inr=495000.0,
                repair_estimate_status=RepairEstimateStatusEnum.SKIPPED,
                rationale="Invalid",
            )

    def test_populated_unverified_placeholder_and_missing_combinations_stay_unavailable(self):
        svc = RepairEstimationService()
        defects = [
            ConfirmedDefect(
                damage_class=CarDDDamageClass.DENT,
                severity=DefectSeverityEnum.MINOR,
                source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            ),
            ConfirmedDefect(
                damage_class=CarDDDamageClass.GLASS_SHATTER,
                severity=DefectSeverityEnum.MINOR,  # Missing in catalog
                source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            ),
        ]

        est, val = svc.calculate_repair_estimate(
            confirmed_defects=defects,
            assessment_state=AssessmentStateEnum.DEFECTS_CONFIRMED,
            base_price_inr=469292.63,
        )
        assert est.status is RepairEstimateStatusEnum.UNAVAILABLE
        assert est.total_repair_min is None
        assert est.total_repair_max is None
        assert val.min_adjusted_price_inr is None
        assert val.max_adjusted_price_inr is None
        assert val.base_price_inr == 469292.63

        # Informational-only placeholder breakdown preserved without applying deductions
        assert est.unverified_reference_costs is not None
        assert est.unverified_reference_costs.title == "Unverified Reference Costs — Informational Only"
        assert est.unverified_reference_costs.informational_only is True
        assert est.unverified_reference_costs.applied_to_valuation is False
        assert len(est.unverified_reference_costs.items) == 1
        assert est.unverified_reference_costs.items[0].verification_status == "UNVERIFIED_PLACEHOLDER"
        assert est.unverified_reference_costs.missing_combinations == ("glass_shatter:minor",)

    def test_undamaged_and_all_rejected_allow_zero_deduction_while_no_images_skips(self):
        svc = RepairEstimationService()

        est_clean, val_clean = svc.calculate_repair_estimate(
            confirmed_defects=(),
            assessment_state=AssessmentStateEnum.ALL_DEFECTS_REJECTED,
            base_price_inr=500000.0,
        )
        assert est_clean.status is RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED
        assert est_clean.total_repair_min == 0.0
        assert val_clean.min_adjusted_price_inr == 500000.0
        assert val_clean.max_adjusted_price_inr == 500000.0

        est_skip, val_skip = svc.calculate_repair_estimate(
            confirmed_defects=(),
            assessment_state=AssessmentStateEnum.NO_IMAGES_PROVIDED,
            base_price_inr=500000.0,
        )
        assert est_skip.status is RepairEstimateStatusEnum.SKIPPED
        assert est_skip.total_repair_min is None
        assert val_skip.min_adjusted_price_inr is None
        assert val_skip.max_adjusted_price_inr is None

        est_unavail, val_unavail = svc.calculate_repair_estimate(
            confirmed_defects=(),
            assessment_state=AssessmentStateEnum.PERCEPTION_UNAVAILABLE,
            base_price_inr=500000.0,
        )
        assert est_unavail.status is RepairEstimateStatusEnum.SKIPPED
        assert val_unavail.min_adjusted_price_inr is None


class TestGeminiExplanationService:
    """Tests read-only Gemini isolation, key redaction, and deterministic fallback."""

    def test_missing_api_key_falls_back_deterministically_without_blocking(self, pricing_service, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        app_svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=None,
            gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
        )
        session = app_svc.start_session(_swift_spec())
        app_svc.submit_review(session.session_id, confirm_undamaged=True)
        report = app_svc.finalize_appraisal(session.session_id)

        assert report.gemini_explanation.status is GeminiExplanationStatusEnum.FALLBACK_TEMPLATE
        assert "Deterministic Appraisal Summary" in report.gemini_explanation.narrative_markdown
        assert "GEMINI_API_KEY is not configured" in (report.gemini_explanation.notice or "")

    def test_gemini_error_redacts_api_key_and_preserves_report(self, pricing_service):
        secret_key = "secret-gemini-key-12345"

        class BrokenModels:
            def generate_content(self, **kwargs):
                raise RuntimeError(f"Auth failure with key={secret_key}")

        fake_client = SimpleNamespace(models=BrokenModels())
        gemini_svc = GeminiExplanationService(
            api_key=secret_key,
            model_id="gemini-2.0-flash",
            client=fake_client,
            load_env_file=False,
        )
        app_svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=None,
            gemini_service=gemini_svc,
        )
        session = app_svc.start_session(_swift_spec())
        app_svc.submit_review(session.session_id, confirm_undamaged=True)
        report = app_svc.finalize_appraisal(session.session_id)

        assert report.gemini_explanation.status is GeminiExplanationStatusEnum.FALLBACK_TEMPLATE
        assert secret_key not in report.gemini_explanation.narrative_markdown
        assert secret_key not in (report.gemini_explanation.notice or "")
        assert "[REDACTED]" in (report.gemini_explanation.notice or "")

    def test_gemini_live_client_returns_readonly_narrative_without_mutating_numbers(self, pricing_service):
        class OkModels:
            def generate_content(self, **kwargs):
                payload = json.loads(kwargs["contents"])
                return SimpleNamespace(
                    text=(
                        f"### Executive Summary\nBase value INR {payload['tier1_base_price_inr']:,.2f}. "
                        f"Tier 3 status: {payload['tier3_repair_status']}."
                    )
                )

        fake_client = SimpleNamespace(models=OkModels())
        app_svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=None,
            gemini_service=GeminiExplanationService(
                api_key="dummy-key",
                model_id="gemini-2.0-flash",
                client=fake_client,
                load_env_file=False,
            ),
        )
        session = app_svc.start_session(_swift_spec())
        app_svc.submit_review(session.session_id, confirm_undamaged=True)
        report = app_svc.finalize_appraisal(session.session_id)

        assert report.gemini_explanation.status is GeminiExplanationStatusEnum.GEMINI_LIVE
        assert report.gemini_explanation.model_used == "gemini-2.0-flash"
        assert "Executive Summary" in report.gemini_explanation.narrative_markdown


class TestAppraisalServiceOrchestration:
    """End-to-end orchestration tests preserving Phase 7B custody and governance."""

    def test_end_to_end_perception_review_governance_and_strict_repair(self, pricing_service):
        img = _make_image("left_door.png", VehicleView.SIDE_LEFT)
        dmg_svc = _make_damage_service(
            {
                img.image_id: (
                    {"class_id": 0, "confidence": 0.86, "bbox_xyxy": [0.1, 0.2, 0.5, 0.6]},
                    {"class_id": 1, "confidence": 0.42, "bbox_xyxy": [0.6, 0.5, 0.8, 0.7]},
                )
            }
        )
        app_svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=dmg_svc,
            gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
        )

        session = app_svc.start_session(_swift_spec(), uploaded_images=[img])
        state = app_svc.get_session_state(session.session_id)
        expected_base = state["pricing_response"].predicted_base_price
        assert len(session.pending_detection_ids) == 2

        # Finalizing before review must block and never invoke Tier 3
        with pytest.raises(UnreviewedDetectionsPendingError):
            app_svc.finalize_appraisal(session.session_id)

        d1, d2 = session.detection_batch.detections
        # Partial review -> still blocked
        app_svc.submit_review(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d1.detection_id,
                    action=ReviewActionEnum.CONFIRMED,
                    severity=DefectSeverityEnum.MODERATE,
                )
            ],
        )
        with pytest.raises(UnreviewedDetectionsPendingError):
            app_svc.finalize_appraisal(session.session_id)

        # Complete review by rejecting d2
        app_svc.submit_review(
            session.session_id,
            decisions=[
                HumanReviewDecision(
                    detection_id=d2.detection_id,
                    action=ReviewActionEnum.REJECTED,
                    audit_reason="Reflection glare",
                )
            ],
        )
        report = app_svc.finalize_appraisal(session.session_id)

        assert isinstance(report, FinalAppraisalReport)
        assert report.tier1_pricing.predicted_base_price == expected_base
        assert report.governance_audit.governance_compliant is True
        assert "TRUSTED_LIFECYCLE_CUSTODY_VERIFIED" in report.governance_audit.checks_passed
        assert report.confirmed_yolo_defects_count == 1
        assert report.rejected_detections_count == 1
        assert report.tier3_repair_estimate.status is RepairEstimateStatusEnum.UNAVAILABLE
        assert report.tier3_repair_estimate.total_repair_min is None
        assert report.indicative_valuation.min_adjusted_price_inr is None
        assert report.tier3_repair_estimate.unverified_reference_costs is not None
        assert report.cardd_model_identifier == EXPECTED_CARDD_MODEL_IDENTIFIER

    def test_perception_unavailable_manual_defect_and_uninspected_modes(self, pricing_service):
        # Local CPU mode with damage_service=None when images are uploaded -> PERCEPTION_UNAVAILABLE
        img = _make_image("walkaround.png", VehicleView.REAR)
        app_svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=None,
            gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
        )

        # Case A: images uploaded but perception unavailable, appraiser logs manual defect
        s1 = app_svc.start_session(_swift_spec(), uploaded_images=[img])
        assert s1.assessment_state is AssessmentStateEnum.PERCEPTION_UNAVAILABLE
        manual = ConfirmedDefect(
            damage_class=CarDDDamageClass.LAMP_BROKEN,
            severity=DefectSeverityEnum.MODERATE,
            source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
            image_id=img.image_id,
            vehicle_view=VehicleView.REAR,
            notes="Broken taillamp lens noted visually",
        )
        app_svc.submit_review(s1.session_id, manual_defects=[manual])
        r1 = app_svc.finalize_appraisal(s1.session_id)
        assert r1.assessment_state is AssessmentStateEnum.DEFECTS_CONFIRMED
        assert r1.tier3_repair_estimate.status is RepairEstimateStatusEnum.UNAVAILABLE
        assert r1.tier3_repair_estimate.unverified_reference_costs is not None
        assert len(r1.tier3_repair_estimate.unverified_reference_costs.items) == 1

        # Case B: no images provided and no manual defects -> Tier 3 SKIPPED (not NO_DEFECTS_CONFIRMED)
        s2 = app_svc.start_session(_swift_spec(), uploaded_images=())
        assert s2.assessment_state is AssessmentStateEnum.NO_IMAGES_PROVIDED
        app_svc.submit_review(s2.session_id, confirm_undamaged=True)
        r2 = app_svc.finalize_appraisal(s2.session_id)
        assert r2.tier3_repair_estimate.status is RepairEstimateStatusEnum.SKIPPED
        assert r2.indicative_valuation.min_adjusted_price_inr is None

        with pytest.raises(ReviewSessionNotFoundError):
            app_svc.finalize_appraisal("nonexistent-id")
