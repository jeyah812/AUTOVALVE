"""Phase 9 comprehensive backend validation suite (59 test cases across 10 categories)."""

from __future__ import annotations

import json
import math
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api_app import _build_optional_damage_service, create_app
from appraisal_schemas import RepairEstimateStatusEnum
from appraisal_service import AppraisalService
from damage_exceptions import (
    CheckpointIntegrityError,
    CheckpointNotFoundError,
    ImageValidationError,
    InferenceBackendError,
    TaxonomyMismatchError,
)
from damage_schemas import (
    EXPECTED_CARDD_CLASSES,
    CarDDDamageClass,
    DamageDetectionBatch,
    DetectionRunStatus,
    ImageInferenceResult,
    VehicleView,
)
from damage_service import DamageDetectionService
from exceptions import InvalidSpecificationError
from gemini_service import GeminiExplanationService
from governance_service import GovernanceService
from human_review_service import HumanReviewService
from image_validation import validate_uploaded_image
from repair_service import RepairEstimationService
from review_exceptions import (
    GovernanceViolationError,
    InvalidReviewDecisionError,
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
    HumanReviewStatusEnum,
    ReviewActionEnum,
    verify_pricing_log_consistency,
)
from schemas import VehicleSpecification
from yolo_inference_adapter import (
    EXPECTED_CARDD_MODEL_IDENTIFIER,
    EXPECTED_CARDD_SHA256,
    UltralyticsYoloAdapter,
    validate_cardd_class_names,
)


_REPO_ROOT = Path(__file__).resolve().parents[3]
_CARDD_CHECKPOINT = _REPO_ROOT / "models" / "cardd_best.pt"
_COCO_BEST = _REPO_ROOT / "models" / "best.pt"
_COCO_YOLO11S = _REPO_ROOT / "models" / "yolo11s.pt"
_SAMPLE_VIEW_1 = _REPO_ROOT / "sample_images" / "sample_car_view1.jpg"
_SAMPLE_VIEW_3 = _REPO_ROOT / "sample_images" / "sample_car_view3.jpg"


def _make_encoded_image(fmt: str = "PNG", size: tuple[int, int] = (64, 48), color: tuple[int, int, int] = (30, 60, 90)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def _swift_spec() -> dict:
    return {
        "brand": "Maruti",
        "model": "Swift",
        "vehicle_age": 5,
        "km_driven": 42000,
        "seller_type": "Individual",
        "fuel_type": "Petrol",
        "transmission_type": "Manual",
    }


def _make_stub_client(pricing_service, monkeypatch, predictions=(), gemini_service=None):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    class _StubAdapter:
        model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
        class_names = EXPECTED_CARDD_CLASSES

        def predict(self, image, confidence_threshold, config):
            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=2.5,
                predictions=predictions,
            )

    svc = AppraisalService(
        pricing_service=pricing_service,
        damage_service=DamageDetectionService(_StubAdapter()),
        gemini_service=gemini_service or GeminiExplanationService(api_key="", load_env_file=False),
    )
    return TestClient(create_app(appraisal_service=svc, load_env_file=False))


def _make_no_perception_client(pricing_service, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    svc = AppraisalService(
        pricing_service=pricing_service,
        damage_service=None,
        gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
    )
    return TestClient(create_app(appraisal_service=svc, load_env_file=False))


@pytest.fixture(scope="module")
def authentic_cpu_adapter() -> UltralyticsYoloAdapter:
    assert _CARDD_CHECKPOINT.is_file(), f"Missing authentic checkpoint: {_CARDD_CHECKPOINT}"
    return UltralyticsYoloAdapter(checkpoint_path=_CARDD_CHECKPOINT, device="cpu")


# =====================================================================
# Category 1: Health, Metadata & Model Lab Evidence Endpoints (5 tests)
# =====================================================================

class TestCategory01HealthMetadataEvidence:
    def test_cat1_health_reports_authentic_cardd_active(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=DamageDetectionService(authentic_cpu_adapter),
            gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
        )
        client = TestClient(create_app(appraisal_service=svc, load_env_file=False))
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["catboost_loaded"] is True
        assert body["perception_configured"] is True
        assert body["cardd_model_identifier"] == EXPECTED_CARDD_MODEL_IDENTIFIER
        assert body["cardd_expected_sha256"] == EXPECTED_CARDD_SHA256
        assert body["repair_catalog_verification_status"] == "UNVERIFIED_PENDING_EMPIRICAL_AUDIT"

    def test_cat1_health_gemini_configured_flag_reflects_env(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        assert client.get("/api/health").json()["gemini_configured"] is False
        monkeypatch.setenv("GEMINI_API_KEY", "test-server-only-placeholder")
        body = client.get("/api/health").json()
        assert body["gemini_configured"] is True
        assert "test-server-only-placeholder" not in json.dumps(body)

    def test_cat1_metadata_canonical_vocab_and_bounds(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        res = client.get("/api/metadata")
        assert res.status_code == 200
        data = res.json()
        assert len(data["trained_brands"]) == 32
        assert len(data["trained_models"]) == 120
        assert data["damage_classes"] == list(EXPECTED_CARDD_CLASSES.values())
        assert data["severities"] == ["minor", "moderate", "severe"]
        assert "front" in data["vehicle_views"]
        assert data["feature_bounds"]["vehicle_age"] == {"min": 0, "max": 30}
        assert data["feature_bounds"]["km_driven"] == {"min": 100, "max": 1000000}

    def test_cat1_model_lab_evidence_contract(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        res = client.get("/api/model-lab/evidence")
        assert res.status_code == 200
        data = res.json()
        assert data["datasets"]["cardekho"]["modeling_rows"] == 15402
        assert data["datasets"]["cardd"]["total_images"] == 4000
        assert len(data["pricing_leaderboard"]) == 7
        assert data["yolo_validation"]["authentic_sha256"] == EXPECTED_CARDD_SHA256
        assert data["yolo_validation"]["test_374_metrics"]["map50"] == 0.750

    def test_cat1_model_lab_example_path_traversal_rejected(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        assert client.get("/api/model-lab/examples/nonexistent_file.jpg").status_code == 404
        assert client.get("/api/model-lab/examples/..%5C..%5Capi_app.py").status_code in (400, 404)


# =====================================================================
# Category 2: CatBoost Pricing & Input Validation (8 tests)
# =====================================================================

class TestCategory02CatBoostPricingValidation:
    def test_cat2_vehicle_age_boundaries(self, pricing_service):
        for age in (0, 30):
            spec = _swift_spec() | {"vehicle_age": age}
            resp = pricing_service.predict_base_price(spec)
            assert resp.predicted_base_price > 0
        for bad_age in (-1, 31):
            with pytest.raises(InvalidSpecificationError):
                pricing_service.predict_base_price(_swift_spec() | {"vehicle_age": bad_age})

    def test_cat2_km_driven_boundaries(self, pricing_service):
        for km in (100, 1_000_000):
            resp = pricing_service.predict_base_price(_swift_spec() | {"km_driven": km})
            assert resp.predicted_base_price > 0
        for bad_km in (99, 1_000_001):
            with pytest.raises(InvalidSpecificationError):
                pricing_service.predict_base_price(_swift_spec() | {"km_driven": bad_km})

    def test_cat2_extra_forbidden_fields_rejected(self, pricing_service):
        with pytest.raises(InvalidSpecificationError):
            pricing_service.predict_base_price(_swift_spec() | {"variant": "VXI", "location": "Bengaluru"})

    def test_cat2_case_insensitive_brand_model_normalization(self):
        spec = VehicleSpecification(
            brand="  maruti ",
            model=" swift ",
            vehicle_age=5,
            km_driven=42000,
            seller_type="Individual",
            fuel_type="Petrol",
            transmission_type="Manual",
        )
        assert spec.brand == "Maruti"
        assert spec.model == "Swift"
        assert spec.is_out_of_vocabulary is False

    def test_cat2_optional_powertrain_specs_vs_median_imputation(self, pricing_service):
        minimal = pricing_service.predict_base_price(_swift_spec())
        explicit = pricing_service.predict_base_price(
            _swift_spec() | {"mileage": 21.21, "engine": 1197.0, "max_power": 81.8, "seats": 5.0}
        )
        assert minimal.predicted_base_price > 0
        assert explicit.predicted_base_price > 0
        assert minimal.confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"

    def test_cat2_optional_bounds_rejected(self, pricing_service):
        for patch in ({"mileage": 0.5}, {"engine": 499.0}, {"max_power": 1001.0}, {"seats": 1.0}):
            with pytest.raises(InvalidSpecificationError):
                pricing_service.predict_base_price(_swift_spec() | patch)

    def test_cat2_oov_brand_and_model_flags_warning(self, pricing_service):
        resp = pricing_service.predict_base_price(
            {
                "brand": "Tesla",
                "model": "Model 3",
                "vehicle_age": 2,
                "km_driven": 15000,
                "seller_type": "Individual",
                "fuel_type": "Electric",
                "transmission_type": "Automatic",
            }
        )
        assert resp.is_out_of_vocabulary is True
        assert resp.out_of_vocabulary_warning is not None
        assert resp.predicted_base_price > 0

    def test_cat2_expm1_log_prediction_consistency(self, pricing_service):
        resp = pricing_service.predict_base_price(_swift_spec())
        ok, tol = verify_pricing_log_consistency(resp.predicted_base_price, resp.log_prediction)
        assert ok is True
        assert abs(math.expm1(resp.log_prediction) - resp.predicted_base_price) <= tol


# =====================================================================
# Category 3: Authentic YOLO Checkpoint Loading & Inference (6 tests)
# =====================================================================

class TestCategory03AuthenticYoloCheckpoint:
    def test_cat3_authentic_checkpoint_sha256_and_classes(self, authentic_cpu_adapter):
        assert authentic_cpu_adapter.checkpoint_sha256 == EXPECTED_CARDD_SHA256
        assert authentic_cpu_adapter.model_identifier == EXPECTED_CARDD_MODEL_IDENTIFIER
        assert dict(authentic_cpu_adapter.class_names) == dict(EXPECTED_CARDD_CLASSES)

    def test_cat3_generic_coco_weights_strictly_rejected(self, monkeypatch):
        for coco_path in (_COCO_BEST, _COCO_YOLO11S):
            assert coco_path.is_file()
            with pytest.raises(CheckpointIntegrityError):
                UltralyticsYoloAdapter(checkpoint_path=coco_path, device="cpu")
            monkeypatch.setenv("AUTOVALUE_CARDD_CHECKPOINT_PATH", str(coco_path))
            monkeypatch.setenv("AUTOVALUE_CARDD_DEVICE", "cpu")
            assert _build_optional_damage_service() is None

    def test_cat3_missing_checkpoint_and_bad_device_rejected(self):
        with pytest.raises(CheckpointNotFoundError):
            UltralyticsYoloAdapter(checkpoint_path=_REPO_ROOT / "models" / "does_not_exist.pt", device="cpu")
        with pytest.raises(InferenceBackendError):
            UltralyticsYoloAdapter(checkpoint_path=_CARDD_CHECKPOINT, device="tpu")

    def test_cat3_taxonomy_mismatch_rejected(self):
        with pytest.raises(TaxonomyMismatchError):
            validate_cardd_class_names({0: "person", 1: "bicycle", 2: "car"})
        swapped = {0: "scratch", 1: "dent", 2: "crack", 3: "glass_shatter", 4: "lamp_broken", 5: "tire_flat"}
        with pytest.raises(TaxonomyMismatchError):
            validate_cardd_class_names(swapped)

    def test_cat3_real_cpu_inference_on_sample_vehicle_image(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        uploaded = validate_uploaded_image(
            image_bytes=_SAMPLE_VIEW_1.read_bytes(),
            file_name=_SAMPLE_VIEW_1.name,
            vehicle_view=VehicleView.FRONT,
            mime_type="image/jpeg",
        )
        batch = svc.detect_defects([uploaded], conf_threshold=0.25)
        assert batch.status in (DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED, DetectionRunStatus.ZERO_DETECTIONS_LOGGED)
        assert len(batch.image_results) == 1
        assert batch.image_results[0].inference_time_ms >= 0.0
        allowed = set(EXPECTED_CARDD_CLASSES.values())
        for det in batch.detections:
            assert det.damage_class.value in allowed
            assert det.review_status.value == "PENDING_REVIEW"
            x1, y1, x2, y2 = det.bbox_xyxy
            assert 0.0 <= x1 < x2 <= 1.0
            assert 0.0 <= y1 < y2 <= 1.0
            assert 0.25 <= det.confidence <= 1.0

    def test_cat3_confidence_threshold_below_025_rejected(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        with pytest.raises(ValueError):
            svc.detect_defects([], conf_threshold=0.20)


# =====================================================================
# Category 4: Image Validation, File Types & Upload Limits (6 tests)
# =====================================================================

class TestCategory04ImageValidation:
    @pytest.mark.parametrize("fmt,ext,mime", [("JPEG", ".jpg", "image/jpeg"), ("PNG", ".png", "image/png"), ("WEBP", ".webp", "image/webp")])
    def test_cat4_valid_formats_accepted(self, fmt, ext, mime):
        payload = _make_encoded_image(fmt=fmt)
        up = validate_uploaded_image(payload, f"car{ext}", VehicleView.FRONT, mime_type=mime)
        assert up.mime_type == mime
        assert up.width == 64
        assert up.height == 48
        assert len(up.sha256_hash) == 64

    def test_cat4_extension_mismatch_rejected(self):
        with pytest.raises(ImageValidationError):
            validate_uploaded_image(_make_encoded_image("JPEG"), "fake.png", VehicleView.FRONT)

    def test_cat4_declared_mime_mismatch_rejected(self):
        with pytest.raises(ImageValidationError):
            validate_uploaded_image(_make_encoded_image("PNG"), "ok.png", VehicleView.FRONT, mime_type="image/jpeg")

    def test_cat4_empty_and_corrupt_bytes_rejected(self):
        with pytest.raises(ImageValidationError):
            validate_uploaded_image(b"", "empty.png", VehicleView.FRONT)
        with pytest.raises(ImageValidationError):
            validate_uploaded_image(b"not-an-image", "bad.png", VehicleView.FRONT)

    def test_cat4_oversize_image_rejected(self):
        payload = _make_encoded_image("PNG")
        with pytest.raises(ImageValidationError):
            validate_uploaded_image(payload, "tiny.png", VehicleView.FRONT, max_bytes=len(payload) - 1)

    def test_cat4_api_views_length_and_invalid_view_422(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        res1 = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front", "rear"])},
            files=[("images", ("front.png", _make_encoded_image("PNG"), "image/png"))],
        )
        assert res1.status_code == 422
        res2 = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["roof_top"])},
            files=[("images", ("front.png", _make_encoded_image("PNG"), "image/png"))],
        )
        assert res2.status_code == 422


# =====================================================================
# Category 5: Human Review Decisions (6 tests)
# =====================================================================

class TestCategory05HumanReviewDecisions:
    def test_cat5_confirm_detection_with_severity(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=({"class_id": 0, "confidence": 0.85, "bbox_xyxy": [0.1, 0.2, 0.4, 0.5]},),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        det_id = sess["pending_detection_ids"][0]
        rev = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"decisions": [{"detection_id": det_id, "action": "CONFIRMED", "severity": "moderate"}]},
        )
        assert rev.status_code == 200
        body = rev.json()
        assert body["assessment_state"] == "DEFECTS_CONFIRMED"
        assert body["confirmed_defects"][0]["severity"] == "moderate"
        assert body["confirmed_defects"][0]["source"] == "yolo_confirmed"

    def test_cat5_modify_detection_class_and_severity(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=({"class_id": 0, "confidence": 0.72, "bbox_xyxy": [0.1, 0.1, 0.5, 0.5]},),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["side_left"])},
            files=[("images", ("l.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        det_id = sess["pending_detection_ids"][0]
        rev = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "decisions": [
                    {
                        "detection_id": det_id,
                        "action": "MODIFIED",
                        "modified_damage_class": "scratch",
                        "severity": "severe",
                    }
                ]
            },
        )
        assert rev.status_code == 200
        defect = rev.json()["confirmed_defects"][0]
        assert defect["damage_class"] == "scratch"
        assert defect["severity"] == "severe"

    def test_cat5_modify_without_changes_rejected(self):
        with pytest.raises(ValueError):
            HumanReviewDecision(detection_id="d1", action=ReviewActionEnum.MODIFIED)

    def test_cat5_reject_requires_reason_and_transitions_all_rejected(self, pricing_service, monkeypatch):
        with pytest.raises(ValueError):
            HumanReviewDecision(detection_id="d1", action=ReviewActionEnum.REJECTED, audit_reason="   ")
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=({"class_id": 1, "confidence": 0.55, "bbox_xyxy": [0.2, 0.2, 0.6, 0.6]},),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["rear"])},
            files=[("images", ("r.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        det_id = sess["pending_detection_ids"][0]
        rev = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"decisions": [{"detection_id": det_id, "action": "REJECTED", "audit_reason": "Specular glare artifact"}]},
        )
        assert rev.status_code == 200
        body = rev.json()
        assert body["assessment_state"] == "ALL_DEFECTS_REJECTED"
        assert body["rejected_detections_count"] == 1
        assert body["confirmed_defects"] == []

    def test_cat5_unknown_detection_and_duplicate_decisions_rejected(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=({"class_id": 0, "confidence": 0.70, "bbox_xyxy": [0.1, 0.1, 0.4, 0.4]},),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        det_id = sess["pending_detection_ids"][0]
        bad_id = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"decisions": [{"detection_id": "missing-id", "action": "CONFIRMED", "severity": "minor"}]},
        )
        assert bad_id.status_code == 404
        dup_id = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "decisions": [
                    {"detection_id": det_id, "action": "CONFIRMED", "severity": "minor"},
                    {"detection_id": det_id, "action": "CONFIRMED", "severity": "severe"},
                ]
            },
        )
        assert dup_id.status_code == 422

    def test_cat5_partial_review_progression(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=(
                {"class_id": 0, "confidence": 0.80, "bbox_xyxy": [0.1, 0.1, 0.3, 0.3]},
                {"class_id": 1, "confidence": 0.65, "bbox_xyxy": [0.4, 0.4, 0.8, 0.8]},
            ),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        d1, d2 = sess["pending_detection_ids"]
        step1 = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"decisions": [{"detection_id": d1, "action": "CONFIRMED", "severity": "minor"}]},
        ).json()
        assert step1["review_status"] == "REVIEW_IN_PROGRESS"
        assert step1["pending_review_count"] == 1
        step2 = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"decisions": [{"detection_id": d2, "action": "REJECTED", "audit_reason": "Road dirt"}]},
        ).json()
        assert step2["review_status"] == "REVIEW_COMPLETED"
        assert step2["pending_review_count"] == 0


# =====================================================================
# Category 6: Manual Defect Entry (5 tests)
# =====================================================================

class TestCategory06ManualDefectEntry:
    def test_cat6_manual_defect_in_perception_unavailable_mode(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        assert sess["assessment_state"] == "PERCEPTION_UNAVAILABLE"
        rev = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {
                        "damage_class": "crack",
                        "severity": "moderate",
                        "source": "human_manual_entry",
                        "vehicle_view": "front",
                        "notes": "Lower grille crack",
                    }
                ]
            },
        )
        assert rev.status_code == 200
        assert rev.json()["review_status"] == "REVIEW_COMPLETED"
        assert rev.json()["manual_defects_count"] == 1

    def test_cat6_manual_defect_in_no_images_mode(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(_swift_spec())}).json()
        assert sess["assessment_state"] == "NO_IMAGES_PROVIDED"
        rev = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {
                        "damage_class": "dent",
                        "severity": "minor",
                        "source": "human_manual_entry",
                        "vehicle_view": "side_right",
                    }
                ]
            },
        )
        assert rev.status_code == 200
        assert rev.json()["assessment_state"] == "DEFECTS_CONFIRMED"

    def test_cat6_manual_defect_forbids_detection_reference(self):
        with pytest.raises(ValueError):
            ConfirmedDefect(
                damage_class=CarDDDamageClass.DENT,
                severity=DefectSeverityEnum.MINOR,
                source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
                detection_reference="det-123",
            )

    def test_cat6_undamaged_confirmation_conflicts(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=({"class_id": 0, "confidence": 0.77, "bbox_xyxy": [0.1, 0.1, 0.5, 0.5]},),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        pending_conflict = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"confirm_undamaged": True},
        )
        assert pending_conflict.status_code == 409

        det_id = sess["pending_detection_ids"][0]
        defect_conflict = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "decisions": [{"detection_id": det_id, "action": "CONFIRMED", "severity": "minor"}],
                "confirm_undamaged": True,
            },
        )
        assert defect_conflict.status_code == 422

    def test_cat6_manual_defect_supersedes_prior_undamaged_confirmation(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(_swift_spec())}).json()
        r1 = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"confirm_undamaged": True},
        ).json()
        assert r1["undamaged_confirmed"] is True
        r2 = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {
                        "damage_class": "scratch",
                        "severity": "minor",
                        "source": "human_manual_entry",
                        "vehicle_view": "rear",
                    }
                ]
            },
        ).json()
        assert r2["undamaged_confirmed"] is False
        assert r2["assessment_state"] == "DEFECTS_CONFIRMED"


# =====================================================================
# Category 7: Governance & Custody Verification (6 tests)
# =====================================================================

class TestCategory07GovernanceCustody:
    def test_cat7_pending_review_finalize_rejected_409(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=({"class_id": 0, "confidence": 0.90, "bbox_xyxy": [0.1, 0.1, 0.4, 0.4]},),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        fin = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize")
        assert fin.status_code == 409

    def test_cat7_finalize_rejects_client_body_422(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(_swift_spec())}).json()
        client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True})
        res = client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/finalize",
            json={"confirmed_defects": []},
        )
        assert res.status_code == 422

    def test_cat7_model_copy_and_reconstructed_result_rejected(self, pricing_service):
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing_resp = pricing_service.predict_base_price(_swift_spec())
        sess = review_svc.create_session(pricing_response=pricing_resp)
        valid_res = review_svc.submit_review_decisions(sess.session_id, confirm_undamaged=True)
        copied = valid_res.model_copy()
        reconstructed = HumanReviewResult.model_validate(valid_res.model_dump())
        for forged in (copied, reconstructed):
            audit = gov_svc.audit_review_gate(pricing_resp, None, forged, perception_available=True)
            assert audit.governance_compliant is False

    def test_cat7_stale_revision_replay_rejected(self, pricing_service):
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing_resp = pricing_service.predict_base_price(_swift_spec())
        sess = review_svc.create_session(pricing_response=pricing_resp)
        rev1 = review_svc.submit_review_decisions(sess.session_id, confirm_undamaged=True)
        rev2 = review_svc.submit_review_decisions(
            sess.session_id,
            manual_defects=[
                ConfirmedDefect(
                    damage_class=CarDDDamageClass.SCRATCH,
                    severity=DefectSeverityEnum.MINOR,
                    source=DefectSourceEnum.HUMAN_MANUAL_ENTRY,
                )
            ],
        )
        assert gov_svc.audit_review_gate(pricing_resp, None, rev1).governance_compliant is False
        assert gov_svc.audit_review_gate(pricing_resp, None, rev2).governance_compliant is True

    def test_cat7_direct_create_session_with_external_batch_rejected(self, pricing_service):
        review_svc = HumanReviewService()
        pricing_resp = pricing_service.predict_base_price(_swift_spec())
        batch = DamageDetectionBatch(status=DetectionRunStatus.ZERO_DETECTIONS_LOGGED, interpretation_note="none")
        with pytest.raises(GovernanceViolationError):
            review_svc.create_session(detection_batch=batch, pricing_response=pricing_resp)

    def test_cat7_perception_unavailable_requires_explicit_review_before_finalize(self, pricing_service):
        svc = AppraisalService(pricing_service=pricing_service, damage_service=None)
        up = validate_uploaded_image(_make_encoded_image("PNG"), "f.png", VehicleView.FRONT)
        sess = svc.start_session(_swift_spec(), uploaded_images=[up])
        with pytest.raises(GovernanceViolationError):
            svc.finalize_appraisal(sess.session_id)


# =====================================================================
# Category 8: Price Baseline Invariance & Strict Repair Policy (5 tests)
# =====================================================================

class TestCategory08PriceInvarianceAndRepairPolicy:
    def test_cat8_confirmed_defect_never_deducts_unverified_costs(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        base_price = sess["tier1_pricing"]["predicted_base_price"]
        client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {"damage_class": "dent", "severity": "moderate", "source": "human_manual_entry", "vehicle_view": "front"}
                ]
            },
        )
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["tier1_pricing"]["predicted_base_price"] == base_price
        assert rep["governance_audit"]["base_price_invariant_verified"] is True
        assert rep["tier3_repair_estimate"]["status"] == "Repair estimate unavailable"
        assert rep["tier3_repair_estimate"]["total_repair_min"] is None
        assert rep["indicative_valuation"]["min_adjusted_price_inr"] is None
        assert rep["tier3_repair_estimate"]["unverified_reference_costs"]["applied_to_valuation"] is False

    def test_cat8_missing_catalog_combination_reported_honestly(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(_swift_spec())}).json()
        client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {"damage_class": "glass_shatter", "severity": "minor", "source": "human_manual_entry", "vehicle_view": "front"}
                ]
            },
        )
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        unv = rep["tier3_repair_estimate"]["unverified_reference_costs"]
        assert "glass_shatter:minor" in unv["missing_combinations"]
        assert rep["tier3_repair_estimate"]["total_repair_min"] is None

    def test_cat8_inspected_undamaged_allows_zero_repair_deduction(self, pricing_service, monkeypatch):
        client = _make_stub_client(pricing_service, monkeypatch, predictions=())
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        base_price = sess["tier1_pricing"]["predicted_base_price"]
        client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True})
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["tier3_repair_estimate"]["status"] == RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED.value
        assert rep["tier3_repair_estimate"]["total_repair_min"] == 0.0
        assert rep["indicative_valuation"]["min_adjusted_price_inr"] == base_price

    def test_cat8_no_images_undamaged_gives_skipped_repair(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(_swift_spec())}).json()
        client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True})
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["tier3_repair_estimate"]["status"] == RepairEstimateStatusEnum.SKIPPED.value
        assert rep["tier3_repair_estimate"]["total_repair_min"] is None

    def test_cat8_tampered_base_price_fails_governance(self, pricing_service):
        review_svc = HumanReviewService()
        gov_svc = GovernanceService(review_service=review_svc)
        pricing_resp = pricing_service.predict_base_price(_swift_spec())
        sess = review_svc.create_session(pricing_response=pricing_resp)
        res = review_svc.submit_review_decisions(sess.session_id, confirm_undamaged=True)
        tampered = pricing_resp.model_copy(update={"predicted_base_price": pricing_resp.predicted_base_price + 50000.0})
        audit = gov_svc.audit_review_gate(tampered, None, res)
        assert audit.governance_compliant is False
        assert audit.base_price_invariant_verified is False


# =====================================================================
# Category 9: Gemini Configured & Fallback Behavior (5 tests)
# =====================================================================

class TestCategory09GeminiService:
    def test_cat9_missing_api_key_uses_fallback_template(self, pricing_service):
        gemini = GeminiExplanationService(api_key="", load_env_file=False)
        svc = AppraisalService(pricing_service=pricing_service, gemini_service=gemini)
        sess = svc.start_session(_swift_spec())
        svc.submit_review(sess.session_id, confirm_undamaged=True)
        rep = svc.finalize_appraisal(sess.session_id)
        assert rep.gemini_explanation.status.value == "FALLBACK_TEMPLATE"
        assert "GEMINI_API_KEY" in (rep.gemini_explanation.notice or "")

    def test_cat9_api_exception_redacts_key_and_preserves_report(self, pricing_service):
        secret = "AIzaTestSecretValueShouldBeRedacted123"

        class _BoomModels:
            def generate_content(self, **_kwargs):
                raise RuntimeError(f"upstream failed with key={secret}")

        gemini = GeminiExplanationService(api_key=secret, client=SimpleNamespace(models=_BoomModels()), load_env_file=False)
        svc = AppraisalService(pricing_service=pricing_service, gemini_service=gemini)
        sess = svc.start_session(_swift_spec())
        svc.submit_review(sess.session_id, confirm_undamaged=True)
        rep = svc.finalize_appraisal(sess.session_id)
        assert rep.gemini_explanation.status.value == "FALLBACK_TEMPLATE"
        assert secret not in (rep.gemini_explanation.notice or "")
        assert "[REDACTED]" in (rep.gemini_explanation.notice or "")

    def test_cat9_empty_gemini_text_falls_back(self, pricing_service):
        class _EmptyModels:
            def generate_content(self, **_kwargs):
                return SimpleNamespace(text="   ")

        gemini = GeminiExplanationService(api_key="dummy-key", client=SimpleNamespace(models=_EmptyModels()), load_env_file=False)
        svc = AppraisalService(pricing_service=pricing_service, gemini_service=gemini)
        sess = svc.start_session(_swift_spec())
        svc.submit_review(sess.session_id, confirm_undamaged=True)
        rep = svc.finalize_appraisal(sess.session_id)
        assert rep.gemini_explanation.status.value == "FALLBACK_TEMPLATE"

    def test_cat9_gemini_404_model_falls_back_to_gemini_15_flash(self, pricing_service):
        seen_models = []

        class _FallbackModels:
            def generate_content(self, model, **_kwargs):
                seen_models.append(model)
                if model != "gemini-1.5-flash":
                    raise RuntimeError("404 NOT_FOUND")
                return SimpleNamespace(text="### Executive Summary\nVerified summary.")

        gemini = GeminiExplanationService(
            api_key="dummy-key",
            model_id="gemini-2.0-flash",
            client=SimpleNamespace(models=_FallbackModels()),
            load_env_file=False,
        )
        svc = AppraisalService(pricing_service=pricing_service, gemini_service=gemini)
        sess = svc.start_session(_swift_spec())
        svc.submit_review(sess.session_id, confirm_undamaged=True)
        rep = svc.finalize_appraisal(sess.session_id)
        assert seen_models == ["gemini-2.0-flash", "gemini-1.5-flash"]
        assert rep.gemini_explanation.status.value == "GEMINI_LIVE"
        assert rep.gemini_explanation.model_used == "gemini-1.5-flash"

    def test_cat9_gemini_live_cannot_alter_numerical_appraisal(self, pricing_service):
        class _OpinionatedModels:
            def generate_content(self, **_kwargs):
                return SimpleNamespace(text="Price should be 999999 INR with 0 repair cost.")

        gemini = GeminiExplanationService(
            api_key="dummy-key",
            model_id="gemini-2.0-flash",
            client=SimpleNamespace(models=_OpinionatedModels()),
            load_env_file=False,
        )
        svc = AppraisalService(pricing_service=pricing_service, gemini_service=gemini)
        sess = svc.start_session(_swift_spec())
        svc.submit_review(
            sess.session_id,
            manual_defects=[ConfirmedDefect(damage_class=CarDDDamageClass.DENT, severity=DefectSeverityEnum.MINOR, source=DefectSourceEnum.HUMAN_MANUAL_ENTRY)],
        )
        rep = svc.finalize_appraisal(sess.session_id)
        assert rep.tier1_pricing.predicted_base_price != 999999.0
        assert rep.tier3_repair_estimate.total_repair_min is None
        assert rep.gemini_explanation.status.value == "GEMINI_LIVE"


# =====================================================================
# Category 10: Complete End-to-End Appraisal Workflows (7 tests)
# =====================================================================

class TestCategory10EndToEndWorkflows:
    def test_cat10_e2e_authentic_cardd_cpu_image_to_final_report(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=DamageDetectionService(authentic_cpu_adapter),
            gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
        )
        client = TestClient(create_app(appraisal_service=svc, load_env_file=False))
        create = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("sample_car_view1.jpg", _SAMPLE_VIEW_1.read_bytes(), "image/jpeg"))],
        )
        assert create.status_code == 201
        sess = create.json()
        base_price = sess["tier1_pricing"]["predicted_base_price"]
        assert sess["perception_available"] is True
        assert sess["cardd_model_identifier"] == EXPECTED_CARDD_MODEL_IDENTIFIER

        if sess["pending_detection_ids"]:
            assert client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").status_code == 409
            decisions = [{"detection_id": d, "action": "CONFIRMED", "severity": "minor"} for d in sess["pending_detection_ids"]]
            rev = client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"decisions": decisions})
            assert rev.status_code == 200
        else:
            rev = client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True})
            assert rev.status_code == 200

        fin = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize")
        assert fin.status_code == 200
        rep = fin.json()
        assert rep["tier1_pricing"]["predicted_base_price"] == base_price
        assert rep["governance_audit"]["governance_compliant"] is True

    def test_cat10_e2e_valid_vehicle_without_images(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(_swift_spec())}).json()
        assert sess["assessment_state"] == "NO_IMAGES_PROVIDED"
        assert client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").status_code == 409
        assert client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True}).status_code == 200
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["assessment_state"] == "NO_IMAGES_PROVIDED"
        assert rep["tier3_repair_estimate"]["status"] == "Skipped"

    def test_cat10_e2e_perception_unavailable_manual_defect_flow(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["rear"])},
            files=[("images", ("rear.jpg", _SAMPLE_VIEW_3.read_bytes(), "image/jpeg"))],
        ).json()
        assert sess["assessment_state"] == "PERCEPTION_UNAVAILABLE"
        client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {"damage_class": "lamp_broken", "severity": "severe", "source": "human_manual_entry", "vehicle_view": "rear"}
                ]
            },
        )
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["manual_defects_count"] == 1
        assert rep["tier3_repair_estimate"]["status"] == "Repair estimate unavailable"
        assert rep["indicative_valuation"]["min_adjusted_price_inr"] is None

    def test_cat10_e2e_modified_then_all_rejected_workflow(self, pricing_service, monkeypatch):
        client = _make_stub_client(
            pricing_service,
            monkeypatch,
            predictions=(
                {"class_id": 0, "confidence": 0.61, "bbox_xyxy": [0.1, 0.2, 0.3, 0.4]},
                {"class_id": 1, "confidence": 0.58, "bbox_xyxy": [0.5, 0.5, 0.8, 0.8]},
            ),
        )
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        d1, d2 = sess["pending_detection_ids"]
        client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={"decisions": [{"detection_id": d1, "action": "MODIFIED", "modified_damage_class": "scratch", "severity": "minor"}]},
        )
        client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "decisions": [
                    {"detection_id": d1, "action": "REJECTED", "audit_reason": "False reflection"},
                    {"detection_id": d2, "action": "REJECTED", "audit_reason": "Shadow line"},
                ]
            },
        )
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["assessment_state"] == AssessmentStateEnum.ALL_DEFECTS_REJECTED.value
        assert rep["rejected_detections_count"] == 2
        assert rep["tier3_repair_estimate"]["status"] == "No defects confirmed"
        assert rep["indicative_valuation"]["min_adjusted_price_inr"] == rep["tier1_pricing"]["predicted_base_price"]

    def test_cat10_e2e_duplicate_image_warning_preserved(self, pricing_service, monkeypatch):
        client = _make_stub_client(pricing_service, monkeypatch, predictions=())
        same_png = _make_encoded_image("PNG", color=(90, 90, 90))
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front", "rear"])},
            files=[
                ("images", ("front.png", same_png, "image/png")),
                ("images", ("rear.png", same_png, "image/png")),
            ],
        ).json()
        assert len(sess["duplicate_image_notices"]) == 1
        client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True})
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert len(rep["duplicate_image_notices"]) == 1
        assert rep["governance_audit"]["governance_compliant"] is True

    def test_cat10_e2e_oov_vehicle_workflow(self, pricing_service, monkeypatch):
        client = _make_no_perception_client(pricing_service, monkeypatch)
        oov_spec = {
            "brand": "Tesla",
            "model": "Model 3",
            "vehicle_age": 2,
            "km_driven": 12000,
            "seller_type": "Individual",
            "fuel_type": "Electric",
            "transmission_type": "Automatic",
        }
        sess = client.post("/api/appraisals/sessions", data={"spec_json": json.dumps(oov_spec)}).json()
        assert sess["tier1_pricing"]["is_out_of_vocabulary"] is True
        client.post(f"/api/appraisals/sessions/{sess['session_id']}/review", json={"confirm_undamaged": True})
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["tier1_pricing"]["is_out_of_vocabulary"] is True
        assert rep["governance_audit"]["governance_compliant"] is True

    def test_cat10_e2e_zero_detections_then_manual_defect_with_live_gemini(self, pricing_service, monkeypatch):
        class _LiveModels:
            def generate_content(self, **_kwargs):
                return SimpleNamespace(text="### Executive Summary\nConfirmed crack via manual inspection.")

        gemini = GeminiExplanationService(
            api_key="dummy-key",
            model_id="gemini-2.0-flash",
            client=SimpleNamespace(models=_LiveModels()),
            load_env_file=False,
        )
        client = _make_stub_client(pricing_service, monkeypatch, predictions=(), gemini_service=gemini)
        sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _make_encoded_image("PNG"), "image/png"))],
        ).json()
        assert sess["assessment_state"] == "ZERO_DETECTIONS_LOGGED"
        client.post(
            f"/api/appraisals/sessions/{sess['session_id']}/review",
            json={
                "manual_defects": [
                    {"damage_class": "crack", "severity": "minor", "source": "human_manual_entry", "vehicle_view": "front"}
                ]
            },
        )
        rep = client.post(f"/api/appraisals/sessions/{sess['session_id']}/finalize").json()
        assert rep["assessment_state"] == "DEFECTS_CONFIRMED"
        assert rep["gemini_explanation"]["status"] == "GEMINI_LIVE"
        assert rep["governance_audit"]["governance_compliant"] is True
