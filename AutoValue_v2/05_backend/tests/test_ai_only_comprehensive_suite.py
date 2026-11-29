"""Comprehensive 112-case Phase 10 validation suite for AI_ONLY_DEMO and regressions.

Explicit separation of test types:
- Real model/checkpoint tests use models/catboost_price_model.pkl and models/cardd_best.pt.
- Degraded image condition tests apply deterministic blur/brightness transforms to real vehicle photos.
- Fault-injection and mocked Gemini tests use deterministic client stubs (never presented as live API calls).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance, ImageFilter

from ai_only_gemini_service import AiOnlyGeminiService
from ai_only_schemas import (
    AiDamageAssessmentItem,
    AiGeminiCallStatus,
    AiSeverityEnum,
    PROVISIONAL_VALUATION_STATUS,
)
from ai_only_service import AiOnlyAppraisalService
from ai_only_valuation import calculate_provisional_valuation, compute_bbox_iou
from api_app import _build_optional_damage_service, create_app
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
    DamageDetection,
    DamageDetectionBatch,
    DetectionRunStatus,
    ImageInferenceResult,
    VehicleView,
)
from damage_service import DamageDetectionService
from exceptions import InvalidSpecificationError
from gemini_service import GeminiExplanationService
from image_validation import validate_uploaded_image
from pricing_service import PricingService
from review_schemas import verify_pricing_log_consistency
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
_SAMPLE_1 = _REPO_ROOT / "sample_images" / "sample_car_view1.jpg"
_SAMPLE_2 = _REPO_ROOT / "sample_images" / "sample_car_view2.jpg"
_SAMPLE_3 = _REPO_ROOT / "sample_images" / "sample_car_view3.jpg"
_EXAMPLE_VAL_1193 = _REPO_ROOT / "AutoValue_v2" / "03_model_validation" / "YOLO_PREDICTION_EXAMPLES" / "cardd_val_001193_crack.jpg"


def _swift_spec(**overrides) -> dict:
    base = {
        "brand": "Maruti",
        "model": "Swift",
        "vehicle_age": 5,
        "km_driven": 42000,
        "seller_type": "Individual",
        "fuel_type": "Petrol",
        "transmission_type": "Manual",
    }
    base.update(overrides)
    return base


def _encode_img(fmt: str = "PNG", size: tuple[int, int] = (96, 72), color: tuple[int, int, int] = (50, 80, 120)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def _degraded_jpeg(src_path: Path, blur_radius: float = 0.0, brightness: float = 1.0) -> bytes:
    with Image.open(src_path) as im:
        out = im.convert("RGB")
        if blur_radius > 0:
            out = out.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        if brightness != 1.0:
            out = ImageEnhance.Brightness(out).enhance(brightness)
        buf = BytesIO()
        out.save(buf, format="JPEG")
        return buf.getvalue()


def _make_stub_damage_svc(predictions_by_idx: Sequence[tuple] | None = None) -> DamageDetectionService:
    preds_seq = list(predictions_by_idx or [])

    class _StubAdapter:
        model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
        class_names = EXPECTED_CARDD_CLASSES

        def __init__(self) -> None:
            self.calls = 0

        def predict(self, image, confidence_threshold, config):
            preds = preds_seq[self.calls] if self.calls < len(preds_seq) else ()
            self.calls += 1
            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=2.0,
                predictions=preds,
            )

    return DamageDetectionService(_StubAdapter())


def _fake_gemini_client_for_json(payload_builder, prelim_text="### Preliminary\nOverview", final_text="### Final\nComplete"):
    class _Models:
        def generate_content(self, model, contents, config=None):
            mime = getattr(config, "response_mime_type", None) if config is not None else None
            first_text = contents[0] if isinstance(contents, list) else contents
            if mime == "application/json":
                if isinstance(first_text, str) and "connection_ok" in first_text:
                    return SimpleNamespace(text='{"connection_ok": true}')
                raw_json = payload_builder(first_text)
                return SimpleNamespace(text=raw_json if isinstance(raw_json, str) else json.dumps(raw_json))
            text_blob = first_text if isinstance(first_text, str) else str(first_text)
            if "provisional_adjusted_value_inr" in text_blob or "total_ai_estimated_deduction_inr" in text_blob:
                return SimpleNamespace(text=final_text)
            return SimpleNamespace(text=prelim_text)

    return SimpleNamespace(models=_Models())


@pytest.fixture(scope="module")
def authentic_cpu_adapter() -> UltralyticsYoloAdapter:
    assert _CARDD_CHECKPOINT.is_file()
    return UltralyticsYoloAdapter(checkpoint_path=_CARDD_CHECKPOINT, device="cpu")


# =========================================================================
# Group 1: Gemini Connection & Model Configuration Tests (6 tests)
# =========================================================================

class TestGroup01GeminiConnectionAndModel:
    def test_g1_01_default_model_resolves_to_gemini_3_8_flash(self, monkeypatch):
        monkeypatch.delenv("GEMINI_MODEL_ID", raising=False)
        svc = AiOnlyGeminiService(api_key="", load_env_file=False)
        assert svc.resolve_model_id() == "gemini-3.8-flash"

    def test_g1_02_env_gemini_model_id_overrides_default(self, monkeypatch):
        monkeypatch.setenv("GEMINI_MODEL_ID", "gemini-3.8-flash")
        svc = AiOnlyGeminiService(api_key="", load_env_file=False)
        assert svc.resolve_model_id() == "gemini-3.8-flash"

    def test_g1_03_connection_check_succeeds_with_configured_client(self):
        fake = _fake_gemini_client_for_json(lambda _c: '{"connection_ok": true}')
        svc = AiOnlyGeminiService(api_key="dummy-key", model_id="gemini-3.8-flash", client=fake, load_env_file=False)
        res = svc.test_connection()
        assert res["ok"] is True
        assert res["model_used"] == "gemini-3.8-flash"
        assert res["status"] == "GEMINI_LIVE"

    def test_g1_04_connection_check_without_key_falls_back_cleanly(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        svc = AiOnlyGeminiService(api_key="", load_env_file=False)
        res = svc.test_connection()
        assert res["ok"] is False
        assert res["status"] == "FALLBACK_DETERMINISTIC"
        assert "GEMINI_API_KEY" in res["notice"]

    def test_g1_05_connection_retry_on_503_then_fallback_model(self):
        calls = []

        class _FlakyModels:
            def generate_content(self, model, contents, config=None):
                calls.append(model)
                if model == "gemini-3.8-flash":
                    raise RuntimeError("503 UNAVAILABLE high demand")
                return SimpleNamespace(text='{"connection_ok": true}')

        svc = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=SimpleNamespace(models=_FlakyModels()),
            load_env_file=False,
            max_retries=1,
            retry_delay_seconds=0.0,
            allow_model_fallback=True,
        )
        res = svc.test_connection()
        assert res["ok"] is True
        assert calls[:2] == ["gemini-3.8-flash", "gemini-3.8-flash"]
        assert res["model_used"] == "gemini-3.6-flash"

    def test_g1_06_secret_redacted_in_connection_error_notice(self):
        secret = "AIzaSecretLeakCheck999"

        class _ErrModels:
            def generate_content(self, **_kwargs):
                raise RuntimeError(f"auth error with key {secret}")

        svc = AiOnlyGeminiService(
            api_key=secret,
            model_id="gemini-3.8-flash",
            client=SimpleNamespace(models=_ErrModels()),
            load_env_file=False,
            max_retries=0,
            allow_model_fallback=False,
        )
        res = svc.test_connection()
        assert res["ok"] is False
        assert secret not in res["notice"]
        assert "[REDACTED]" in res["notice"]


# =========================================================================
# Group 2: CatBoost Pricing & Validation Tests (12 tests)
# =========================================================================

class TestGroup02CatBoostPricing:
    @pytest.mark.parametrize(
        "spec_patch",
        [
            {"brand": "Maruti", "model": "Swift", "vehicle_age": 3, "km_driven": 25000},
            {"brand": "Hyundai", "model": "Creta", "vehicle_age": 4, "km_driven": 35000, "fuel_type": "Diesel"},
            {"brand": "Tata", "model": "Nexon", "vehicle_age": 2, "km_driven": 18000, "transmission_type": "Automatic"},
            {"brand": "Toyota", "model": "Fortuner", "vehicle_age": 6, "km_driven": 75000, "fuel_type": "Diesel", "seller_type": "Dealer"},
            {"brand": "Honda", "model": "City", "vehicle_age": 7, "km_driven": 62000, "seller_type": "Trustmark Dealer"},
        ],
    )
    def test_g2_01_valid_indian_vehicle_archetypes_price_in_inr(self, pricing_service, spec_patch):
        resp = pricing_service.predict_base_price(_swift_spec(**spec_patch))
        assert resp.currency == "INR"
        assert resp.predicted_base_price > 0
        ok, _tol = verify_pricing_log_consistency(resp.predicted_base_price, resp.log_prediction)
        assert ok is True

    def test_g2_06_older_vehicle_scores_lower_than_newer_same_model(self, pricing_service):
        newer = pricing_service.predict_base_price(_swift_spec(vehicle_age=1, km_driven=8000))
        older = pricing_service.predict_base_price(_swift_spec(vehicle_age=12, km_driven=110000))
        assert newer.predicted_base_price > older.predicted_base_price

    def test_g2_07_zero_or_negative_km_rejected(self, pricing_service):
        for bad_km in (0, 50, -100, 1_500_000):
            with pytest.raises(InvalidSpecificationError):
                pricing_service.predict_base_price(_swift_spec(km_driven=bad_km))

    def test_g2_08_negative_or_excessive_age_rejected(self, pricing_service):
        for bad_age in (-1, 35):
            with pytest.raises(InvalidSpecificationError):
                pricing_service.predict_base_price(_swift_spec(vehicle_age=bad_age))

    def test_g2_09_invalid_fuel_and_transmission_rejected(self, pricing_service):
        with pytest.raises(InvalidSpecificationError):
            pricing_service.predict_base_price(_swift_spec(fuel_type="Hydrogen"))
        with pytest.raises(InvalidSpecificationError):
            pricing_service.predict_base_price(_swift_spec(transmission_type="CVT"))

    def test_g2_10_missing_required_fields_rejected(self, pricing_service):
        with pytest.raises(InvalidSpecificationError):
            pricing_service.predict_base_price({"brand": "Maruti", "model": "Swift"})

    def test_g2_11_oov_brand_model_sets_advisory_without_crashing(self, pricing_service):
        resp = pricing_service.predict_base_price(_swift_spec(brand="Rivian", model="R1S", fuel_type="Electric", transmission_type="Automatic"))
        assert resp.is_out_of_vocabulary is True
        assert resp.predicted_base_price > 0

    def test_g2_12_catboost_confidence_interval_stays_uncalibrated_none(self, pricing_service):
        resp = pricing_service.predict_base_price(_swift_spec())
        assert resp.confidence_interval_lower_bound is None
        assert resp.confidence_interval_upper_bound is None
        assert resp.confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"


# =========================================================================
# Group 3: YOLO Detection Tests (22 tests — Real Checkpoint + Stub Edge Cases)
# =========================================================================

class TestGroup03YoloDetections:
    def test_g3_01_authentic_checkpoint_verified_hash(self, authentic_cpu_adapter):
        assert authentic_cpu_adapter.checkpoint_sha256 == EXPECTED_CARDD_SHA256
        assert authentic_cpu_adapter.model_identifier == EXPECTED_CARDD_MODEL_IDENTIFIER

    def test_g3_02_authentic_six_class_mapping_exact(self, authentic_cpu_adapter):
        assert dict(authentic_cpu_adapter.class_names) == dict(EXPECTED_CARDD_CLASSES)

    def test_g3_03_rejects_best_pt_coco_weights(self, monkeypatch):
        with pytest.raises(CheckpointIntegrityError):
            UltralyticsYoloAdapter(checkpoint_path=_COCO_BEST, device="cpu")
        monkeypatch.setenv("AUTOVALUE_CARDD_CHECKPOINT_PATH", str(_COCO_BEST))
        assert _build_optional_damage_service() is None

    def test_g3_04_rejects_yolo11s_pt_coco_weights(self, monkeypatch):
        with pytest.raises(CheckpointIntegrityError):
            UltralyticsYoloAdapter(checkpoint_path=_COCO_YOLO11S, device="cpu")
        monkeypatch.setenv("AUTOVALUE_CARDD_CHECKPOINT_PATH", str(_COCO_YOLO11S))
        assert _build_optional_damage_service() is None

    def test_g3_05_rejects_nonexistent_checkpoint_path(self):
        with pytest.raises(CheckpointNotFoundError):
            UltralyticsYoloAdapter(checkpoint_path=_REPO_ROOT / "models" / "missing.pt", device="cpu")

    def test_g3_06_rejects_invalid_device_specifier(self):
        with pytest.raises(InferenceBackendError):
            UltralyticsYoloAdapter(checkpoint_path=_CARDD_CHECKPOINT, device="npu")

    def test_g3_07_real_cpu_inference_sample_car_view1(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        up = validate_uploaded_image(_SAMPLE_1.read_bytes(), _SAMPLE_1.name, VehicleView.FRONT, "image/jpeg")
        batch = svc.detect_defects([up])
        assert batch.image_results[0].inference_time_ms >= 0.0
        for det in batch.detections:
            assert det.damage_class in set(CarDDDamageClass)
            assert det.review_status.value == "PENDING_REVIEW"

    def test_g3_08_real_cpu_inference_sample_car_view2(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        up = validate_uploaded_image(_SAMPLE_2.read_bytes(), _SAMPLE_2.name, VehicleView.SIDE_LEFT, "image/jpeg")
        batch = svc.detect_defects([up])
        assert len(batch.image_results) == 1
        assert batch.image_results[0].vehicle_view is VehicleView.SIDE_LEFT

    def test_g3_09_real_cpu_inference_sample_car_view3_zero_detections(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        up = validate_uploaded_image(_SAMPLE_3.read_bytes(), _SAMPLE_3.name, VehicleView.REAR, "image/jpeg")
        batch = svc.detect_defects([up])
        assert batch.status is DetectionRunStatus.ZERO_DETECTIONS_LOGGED
        assert batch.detections == ()

    def test_g3_10_real_cpu_inference_multi_view_batch(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        imgs = [
            validate_uploaded_image(_SAMPLE_1.read_bytes(), "v1.jpg", VehicleView.FRONT, "image/jpeg"),
            validate_uploaded_image(_SAMPLE_2.read_bytes(), "v2.jpg", VehicleView.SIDE_LEFT, "image/jpeg"),
            validate_uploaded_image(_SAMPLE_3.read_bytes(), "v3.jpg", VehicleView.REAR, "image/jpeg"),
        ]
        batch = svc.detect_defects(imgs)
        assert len(batch.image_results) == 3

    def test_g3_11_real_cpu_inference_blurred_vehicle_image(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        blurred = _degraded_jpeg(_SAMPLE_1, blur_radius=6.0)
        up = validate_uploaded_image(blurred, "blurred_front.jpg", VehicleView.FRONT, "image/jpeg")
        batch = svc.detect_defects([up])
        assert batch.status in (DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED, DetectionRunStatus.ZERO_DETECTIONS_LOGGED)

    def test_g3_12_real_cpu_inference_poor_lighting_vehicle_image(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        dark = _degraded_jpeg(_SAMPLE_1, brightness=0.22)
        up = validate_uploaded_image(dark, "dark_front.jpg", VehicleView.FRONT, "image/jpeg")
        batch = svc.detect_defects([up])
        assert len(batch.image_results) == 1

    def test_g3_13_real_cpu_inference_val_example_1193(self, authentic_cpu_adapter):
        svc = DamageDetectionService(authentic_cpu_adapter)
        up = validate_uploaded_image(_EXAMPLE_VAL_1193.read_bytes(), _EXAMPLE_VAL_1193.name, VehicleView.FRONT, "image/jpeg")
        batch = svc.detect_defects([up])
        assert batch.status is DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED
        assert len(batch.detections) >= 1

    @pytest.mark.parametrize("class_idx,expected_cls", list(EXPECTED_CARDD_CLASSES.items()))
    def test_g3_14_all_six_cardd_classes_supported_by_service(self, class_idx, expected_cls):
        svc = _make_stub_damage_svc([({"class_id": class_idx, "confidence": 0.72, "bbox_xyxy": [0.1, 0.2, 0.5, 0.6]},)])
        up = validate_uploaded_image(_encode_img("PNG"), "cls.png", VehicleView.FRONT, "image/png")
        batch = svc.detect_defects([up])
        assert batch.detections[0].damage_class.value == expected_cls

    def test_g3_20_low_confidence_detection_filtering_and_boundary(self):
        svc = _make_stub_damage_svc([
            (
                {"class_id": 0, "confidence": 0.26, "bbox_xyxy": [0.1, 0.1, 0.4, 0.4]},
                {"class_id": 1, "confidence": 0.75, "bbox_xyxy": [0.5, 0.5, 0.9, 0.9]},
            )
        ])
        up = validate_uploaded_image(_encode_img("PNG"), "low.png", VehicleView.FRONT, "image/png")
        batch = svc.detect_defects([up], conf_threshold=0.50)
        assert len(batch.detections) == 1
        assert batch.detections[0].damage_class is CarDDDamageClass.SCRATCH

    def test_g3_21_overlapping_detections_preserved_verbatim_without_auto_merge(self):
        svc = _make_stub_damage_svc([
            (
                {"class_id": 0, "confidence": 0.85, "bbox_xyxy": [0.1, 0.1, 0.6, 0.6]},
                {"class_id": 0, "confidence": 0.62, "bbox_xyxy": [0.12, 0.12, 0.58, 0.58]},
            )
        ])
        up = validate_uploaded_image(_encode_img("PNG"), "overlap.png", VehicleView.FRONT, "image/png")
        batch = svc.detect_defects([up])
        assert len(batch.detections) == 2

    def test_g3_22_taxonomy_validator_rejects_wrong_class_count(self):
        with pytest.raises(TaxonomyMismatchError):
            validate_cardd_class_names({0: "dent", 1: "scratch"})


# =========================================================================
# Group 4: Gemini Damage Assessment Tests (22 tests — Mocked JSON & Edge Cases)
# =========================================================================

class TestGroup04GeminiDamageAssessment:
    @staticmethod
    def _sample_det(det_id: str = "det-1", cls: CarDDDamageClass = CarDDDamageClass.DENT, conf: float = 0.82, view: VehicleView = VehicleView.FRONT):
        return DamageDetection(
            detection_id=det_id,
            image_id="img-1",
            image_reference="front.png",
            vehicle_view=view,
            damage_class=cls,
            confidence=conf,
            bbox_xyxy=(0.1, 0.2, 0.5, 0.6),
            model_identifier=EXPECTED_CARDD_MODEL_IDENTIFIER,
        )

    @staticmethod
    def _sample_batch(dets):
        status = DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED if dets else DetectionRunStatus.ZERO_DETECTIONS_LOGGED
        return DamageDetectionBatch(status=status, detections=tuple(dets), interpretation_note="Candidates.")

    @staticmethod
    def _valid_item_dict(damage_id="det-1", cat="dent", sev="moderate", cmin=5000, cmax=9000, ded=7000, dup=False, dup_ref=None):
        return {
            "damage_id": damage_id,
            "damage_category": cat,
            "estimated_severity": sev,
            "visual_observations": "Visible crease on bumper panel.",
            "estimated_repair_cost_min": cmin,
            "estimated_repair_cost_max": cmax,
            "suggested_deduction": ded,
            "uncertainty": "Moderate lighting reflection present.",
            "explanation": "Provisional visible dent repair estimate.",
            "is_duplicate": dup,
            "duplicate_of_damage_id": dup_ref,
        }

    def test_g4_01_valid_structured_json_assessment_parsed(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        client = _fake_gemini_client_for_json(lambda _c: {"assessments": [self._valid_item_dict()]})
        svc = AiOnlyGeminiService(api_key="dummy", model_id="gemini-3.8-flash", client=client, load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.GEMINI_LIVE
        assert res.parsed_valid is True
        assert res.assessments[0].estimated_severity is AiSeverityEnum.MODERATE
        assert res.assessments[0].suggested_deduction == 7000.0

    def test_g4_02_fenced_markdown_json_parsed_safely(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        fenced = "```json\n" + json.dumps({"assessments": [self._valid_item_dict()]}) + "\n```"
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: fenced), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.GEMINI_LIVE

    @pytest.mark.parametrize("cat,sev", [
        ("dent", "minor"), ("dent", "severe"), ("scratch", "minor"),
        ("crack", "moderate"), ("glass_shatter", "severe"),
        ("lamp_broken", "moderate"), ("tire_flat", "severe"),
    ])
    def test_g4_03_all_damage_classes_and_severities_supported(self, pricing_service, cat, sev):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det(cls=CarDDDamageClass(cat))
        payload = {"assessments": [self._valid_item_dict(cat=cat, sev=sev)]}
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: payload), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.assessments[0].damage_category.value == cat
        assert res.assessments[0].estimated_severity.value == sev

    def test_g4_10_invalid_json_triggers_honest_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: "{broken json"), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert res.parsed_valid is False
        assert len(res.assessments) == 1

    def test_g4_11_missing_required_fields_rejected_to_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        bad = self._valid_item_dict()
        del bad["uncertainty"]
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: {"assessments": [bad]}), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert res.parsed_valid is False

    def test_g4_12_negative_repair_cost_rejected_to_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        bad = self._valid_item_dict(cmin=-500, cmax=3000)
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: {"assessments": [bad]}), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert res.parsed_valid is False

    def test_g4_13_negative_suggested_deduction_rejected_to_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        bad = self._valid_item_dict(ded=-1000)
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: {"assessments": [bad]}), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC

    def test_g4_14_cost_max_less_than_min_rejected_to_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        bad = self._valid_item_dict(cmin=9000, cmax=4000)
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: {"assessments": [bad]}), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC

    def test_g4_15_invalid_damage_category_rejected_to_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        bad = self._valid_item_dict(cat="rust_corrosion")
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: {"assessments": [bad]}), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC

    def test_g4_16_timeout_exception_uses_deterministic_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()

        class _TimeoutModels:
            def generate_content(self, **_kwargs):
                raise TimeoutError("504 DEADLINE_EXCEEDED")

        svc = AiOnlyGeminiService(
            api_key="dummy",
            client=SimpleNamespace(models=_TimeoutModels()),
            load_env_file=False,
            max_retries=1,
            retry_delay_seconds=0.0,
            allow_model_fallback=False,
        )
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert "504" in (res.notice or "")

    def test_g4_17_404_not_found_falls_back_when_no_live_models(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()

        class _NotFoundModels:
            def generate_content(self, **_kwargs):
                raise RuntimeError("404 NOT_FOUND")

        svc = AiOnlyGeminiService(
            api_key="dummy",
            client=SimpleNamespace(models=_NotFoundModels()),
            load_env_file=False,
            max_retries=0,
            allow_model_fallback=True,
        )
        res = svc.assess_damage(pricing, self._sample_batch([det]), [], True)
        assert res.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert len(res.assessments) == 1

    def test_g4_18_raw_yolo_detections_never_mutated_by_gemini_assessment(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det(cls=CarDDDamageClass.DENT, conf=0.61)
        batch = self._sample_batch([det])
        payload = {"assessments": [self._valid_item_dict(cat="scratch", sev="minor")]}
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: payload), load_env_file=False)
        svc.assess_damage(pricing, batch, [], True)
        assert batch.detections[0].damage_class is CarDDDamageClass.DENT
        assert batch.detections[0].confidence == 0.61

    def test_g4_19_preliminary_explanation_live_and_fallback(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        det = self._sample_det()
        live_svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: "{}", prelim_text="### Live Prelim"), load_env_file=False)
        live = live_svc.generate_preliminary_explanation(pricing, self._sample_batch([det]), True)
        assert live.status is AiGeminiCallStatus.GEMINI_LIVE
        fb_svc = AiOnlyGeminiService(api_key="", load_env_file=False)
        fb = fb_svc.generate_preliminary_explanation(pricing, self._sample_batch([det]), True)
        assert fb.status is AiGeminiCallStatus.FALLBACK_DETERMINISTIC

    def test_g4_20_final_explanation_preserves_provisional_numbers_only(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        item = AiDamageAssessmentItem(**self._valid_item_dict())
        items, val = calculate_provisional_valuation(pricing.predicted_base_price, [item])
        from ai_only_schemas import AiDamageAssessmentBatch
        batch_out = AiDamageAssessmentBatch(status=AiGeminiCallStatus.FALLBACK_DETERMINISTIC, requested_model="gemini-3.8-flash", assessments=items)
        svc = AiOnlyGeminiService(api_key="", load_env_file=False)
        fin = svc.generate_final_explanation(pricing, None, batch_out, val)
        assert PROVISIONAL_VALUATION_STATUS in fin.markdown

    def test_g4_21_unclear_image_zero_yolo_detections_does_not_invent_defects(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        up = validate_uploaded_image(_encode_img("PNG"), "blurry.png", VehicleView.FRONT, "image/png")
        client = _fake_gemini_client_for_json(lambda _c: {"assessments": [], "overall_uncertainty": "Blurry image"})
        svc = AiOnlyGeminiService(api_key="dummy", client=client, load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([]), [up], True)
        assert res.status is AiGeminiCallStatus.GEMINI_LIVE
        assert res.assessments == ()

    def test_g4_22_multiple_detections_aligned_when_id_drifts(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        d1 = self._sample_det("det-real-1")
        d2 = self._sample_det("det-real-2", cls=CarDDDamageClass.SCRATCH)
        payload = {
            "assessments": [
                self._valid_item_dict("wrong-id-a", "dent"),
                self._valid_item_dict("wrong-id-b", "scratch"),
            ]
        }
        svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: payload), load_env_file=False)
        res = svc.assess_damage(pricing, self._sample_batch([d1, d2]), [], True)
        assert [a.damage_id for a in res.assessments] == ["det-real-1", "det-real-2"]
        assert len(res.validation_warnings) == 2


# =========================================================================
# Group 5: Repair Cost & Adjusted Valuation Tests (16 tests)
# =========================================================================

class TestGroup05RepairCostAndValuation:
    @staticmethod
    def _item(dmg_id="d1", cls=CarDDDamageClass.DENT, cmin=3000.0, cmax=6000.0, ded=4500.0, img="img-1", box=(0.1, 0.1, 0.5, 0.5), dup=False, dup_of=None):
        return AiDamageAssessmentItem(
            damage_id=dmg_id,
            damage_category=cls,
            estimated_severity=AiSeverityEnum.MINOR,
            visual_observations="Visible defect.",
            estimated_repair_cost_min=cmin,
            estimated_repair_cost_max=cmax,
            suggested_deduction=ded,
            uncertainty="Low uncertainty.",
            explanation="Provisional estimate.",
            is_duplicate=dup,
            duplicate_of_damage_id=dup_of,
            source_image_id=img,
            bbox_xyxy=box,
        )

    def test_g5_01_zero_assessments_keeps_full_base_price(self):
        items, val = calculate_provisional_valuation(500000.0, [])
        assert items == ()
        assert val.status == PROVISIONAL_VALUATION_STATUS
        assert val.total_ai_estimated_deduction_inr == 0.0
        assert val.provisional_adjusted_value_inr == 500000.0

    def test_g5_02_single_deduction_exact_subtraction(self):
        _, val = calculate_provisional_valuation(500000.0, [self._item(ded=12500.0)])
        assert val.total_ai_estimated_deduction_inr == 12500.0
        assert val.provisional_adjusted_value_inr == 487500.0

    def test_g5_03_multiple_distinct_damages_summed(self):
        items, val = calculate_provisional_valuation(
            600000.0,
            [
                self._item("d1", CarDDDamageClass.DENT, 4000, 7000, 5500, box=(0.05, 0.05, 0.25, 0.25)),
                self._item("d2", CarDDDamageClass.SCRATCH, 2000, 4000, 3000, box=(0.60, 0.60, 0.90, 0.90)),
                self._item("d3", CarDDDamageClass.LAMP_BROKEN, 7000, 11000, 9000, img="img-2"),
            ],
        )
        assert val.deduction_count_applied == 3
        assert val.total_ai_estimated_deduction_inr == 17500.0
        assert val.provisional_adjusted_value_inr == 582500.0
        assert val.total_repair_cost_min_inr == 13000.0
        assert val.total_repair_cost_max_inr == 22000.0

    def test_g5_04_spatial_overlapping_same_class_deduped_by_iou(self):
        items, val = calculate_provisional_valuation(
            500000.0,
            [
                self._item("d1", CarDDDamageClass.DENT, 5000, 9000, 8000, img="img-1", box=(0.1, 0.1, 0.6, 0.6)),
                self._item("d2", CarDDDamageClass.DENT, 4000, 8000, 6000, img="img-1", box=(0.11, 0.11, 0.59, 0.59)),
            ],
        )
        assert val.deduction_count_applied == 1
        assert val.duplicate_suppressed_count == 1
        assert val.total_ai_estimated_deduction_inr == 8000.0
        assert items[1].is_duplicate is True
        assert items[1].applied_deduction == 0.0

    def test_g5_05_explicit_duplicate_flag_deduped(self):
        items, val = calculate_provisional_valuation(
            500000.0,
            [
                self._item("d1", ded=10000, box=(0.1, 0.1, 0.3, 0.3)),
                self._item("d2", ded=10000, box=(0.7, 0.7, 0.9, 0.9), dup=True, dup_of="d1"),
            ],
        )
        assert val.duplicate_suppressed_count == 1
        assert val.total_ai_estimated_deduction_inr == 10000.0

    def test_g5_06_overlapping_different_classes_not_suppressed(self):
        _, val = calculate_provisional_valuation(
            500000.0,
            [
                self._item("d1", CarDDDamageClass.DENT, ded=5000, img="img-1", box=(0.1, 0.1, 0.5, 0.5)),
                self._item("d2", CarDDDamageClass.SCRATCH, ded=3000, img="img-1", box=(0.1, 0.1, 0.5, 0.5)),
            ],
        )
        assert val.deduction_count_applied == 2
        assert val.total_ai_estimated_deduction_inr == 8000.0

    def test_g5_07_non_overlapping_same_class_same_image_counted_separately(self):
        _, val = calculate_provisional_valuation(
            500000.0,
            [
                self._item("d1", CarDDDamageClass.SCRATCH, ded=2500, img="img-1", box=(0.05, 0.05, 0.2, 0.2)),
                self._item("d2", CarDDDamageClass.SCRATCH, ded=2500, img="img-1", box=(0.75, 0.75, 0.95, 0.95)),
            ],
        )
        assert val.deduction_count_applied == 2
        assert val.total_ai_estimated_deduction_inr == 5000.0

    def test_g5_08_excessive_deduction_floored_at_zero_with_warning(self):
        _, val = calculate_provisional_valuation(
            200000.0,
            [self._item("d1", ded=275000.0)],
        )
        assert val.excessive_deduction_capped is True
        assert val.provisional_adjusted_value_inr == 0.0
        assert val.total_ai_estimated_deduction_inr == 275000.0

    def test_g5_09_zero_and_negative_base_price_rejected(self):
        with pytest.raises(ValueError):
            calculate_provisional_valuation(0.0, [])
        with pytest.raises(ValueError):
            calculate_provisional_valuation(-50000.0, [])

    def test_g5_10_non_finite_base_price_rejected(self):
        with pytest.raises(ValueError):
            calculate_provisional_valuation(float("nan"), [])
        with pytest.raises(ValueError):
            calculate_provisional_valuation(float("inf"), [])

    def test_g5_11_negative_cost_rejected_by_schema(self):
        with pytest.raises(ValueError):
            self._item(cmin=-1.0)

    def test_g5_12_negative_deduction_rejected_by_schema(self):
        with pytest.raises(ValueError):
            self._item(ded=-10.0)

    def test_g5_13_repair_max_lt_min_rejected_by_schema(self):
        with pytest.raises(ValueError):
            self._item(cmin=8000.0, cmax=3000.0)

    def test_g5_14_workshop_catalog_explicitly_marked_not_used(self):
        _, val = calculate_provisional_valuation(500000.0, [self._item()])
        assert val.workshop_catalog_status == "SEPARATE_UNVERIFIED_CATALOG_NOT_USED"
        assert "not represent certified" in val.disclaimer

    def test_g5_15_iou_helper_exact_and_disjoint(self):
        assert compute_bbox_iou((0.1, 0.1, 0.5, 0.5), (0.1, 0.1, 0.5, 0.5)) == pytest.approx(1.0)
        assert compute_bbox_iou((0.0, 0.0, 0.2, 0.2), (0.5, 0.5, 0.8, 0.8)) == 0.0

    def test_g5_16_duplicate_damage_ids_suppress_second_deduction(self):
        _, val = calculate_provisional_valuation(
            500000.0,
            [
                self._item("dup-id", ded=4000, img="img-1", box=(0.1, 0.1, 0.3, 0.3)),
                self._item("dup-id", ded=4000, img="img-2", box=(0.1, 0.1, 0.3, 0.3)),
            ],
        )
        assert val.deduction_count_applied == 1
        assert val.duplicate_suppressed_count == 1
        assert val.total_ai_estimated_deduction_inr == 4000.0


# =========================================================================
# Group 6: End-to-End Appraisal Tests (22 tests — Real + Scenario Coverage)
# =========================================================================

class TestGroup06EndToEndAppraisals:
    @staticmethod
    def _build_client(pricing_service, damage_svc, gemini_svc, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        app_svc = AppraisalService(pricing_service=pricing_service, damage_service=damage_svc)
        ai_svc = AiOnlyAppraisalService(
            pricing_service=pricing_service,
            damage_service=damage_svc,
            ai_gemini_service=gemini_svc,
        )
        return TestClient(create_app(appraisal_service=app_svc, ai_only_service=ai_svc, load_env_file=False))

    def test_g6_01_real_cardd_cpu_plus_fallback_e2e_sample1(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        client = self._build_client(
            pricing_service,
            DamageDetectionService(authentic_cpu_adapter),
            AiOnlyGeminiService(api_key="", load_env_file=False),
            monkeypatch,
        )
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("sample_car_view1.jpg", _SAMPLE_1.read_bytes(), "image/jpeg"))],
        )
        assert res.status_code == 201
        body = res.json()
        assert body["workflow_mode"] == "AI_ONLY_DEMO"
        assert body["human_review_required"] is False
        assert body["provisional_valuation"]["status"] == "AI_ESTIMATED_PROVISIONAL"
        assert body["tier1_pricing"]["predicted_base_price"] == body["provisional_valuation"]["predicted_base_price_inr"]
        # Image retrieval works
        img_url = body["uploaded_images"][0]["image_url"]
        assert client.get(img_url).status_code == 200
        assert client.get(f"/api/ai-demo/appraisals/{body['session_id']}").status_code == 200

    def test_g6_02_real_cardd_cpu_clean_sample3_zero_detections_e2e(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        client = self._build_client(
            pricing_service,
            DamageDetectionService(authentic_cpu_adapter),
            AiOnlyGeminiService(api_key="", load_env_file=False),
            monkeypatch,
        )
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["rear"])},
            files=[("images", ("sample_car_view3.jpg", _SAMPLE_3.read_bytes(), "image/jpeg"))],
        )
        assert res.status_code == 201
        body = res.json()
        assert body["detection_batch"]["status"] == "ZERO_DETECTIONS_LOGGED"
        assert body["provisional_valuation"]["total_ai_estimated_deduction_inr"] == 0.0
        assert body["provisional_valuation"]["provisional_adjusted_value_inr"] == body["tier1_pricing"]["predicted_base_price"]

    def test_g6_03_no_images_provided_e2e(self, pricing_service, monkeypatch):
        client = self._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        res = client.post("/api/ai-demo/appraisals", data={"spec_json": json.dumps(_swift_spec())})
        assert res.status_code == 201
        body = res.json()
        assert body["damage_assessment"]["assessments"] == []
        assert body["provisional_valuation"]["provisional_adjusted_value_inr"] == body["tier1_pricing"]["predicted_base_price"]

    @pytest.mark.parametrize(
        "label,class_id,conf,sev,cmin,cmax,ded",
        [
            ("minor_scratch", 1, 0.78, "minor", 1800, 3500, 2500),
            ("moderate_dent", 0, 0.81, "moderate", 5500, 9500, 7500),
            ("severe_dent", 0, 0.92, "severe", 14000, 24000, 18000),
            ("broken_lamp", 4, 0.88, "moderate", 7000, 12000, 9500),
            ("cracked_glass", 3, 0.94, "severe", 11000, 19000, 14500),
            ("flat_tire", 5, 0.91, "moderate", 4000, 8000, 6000),
            ("bumper_crack", 2, 0.76, "minor", 3000, 6000, 4500),
        ],
    )
    def test_g6_04_mocked_single_defect_archetypes_e2e(self, pricing_service, monkeypatch, label, class_id, conf, sev, cmin, cmax, ded):
        dmg_svc = _make_stub_damage_svc([({"class_id": class_id, "confidence": conf, "bbox_xyxy": [0.1, 0.2, 0.5, 0.6]},)])
        cat_name = EXPECTED_CARDD_CLASSES[class_id]

        def _builder(contents):
            parsed = json.loads(contents.split("Payload JSON:\n", 1)[1])
            det = parsed["yolo_candidates"][0]
            return {
                "assessments": [
                    {
                        "damage_id": det["damage_id"],
                        "damage_category": cat_name,
                        "estimated_severity": sev,
                        "visual_observations": f"Scenario {label}",
                        "estimated_repair_cost_min": cmin,
                        "estimated_repair_cost_max": cmax,
                        "suggested_deduction": ded,
                        "uncertainty": "Moderate image perspective uncertainty.",
                        "explanation": f"Mocked AI scenario test for {label}.",
                    }
                ]
            }

        gem_svc = AiOnlyGeminiService(api_key="dummy", model_id="gemini-3.8-flash", client=_fake_gemini_client_for_json(_builder), load_env_file=False)
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", (f"{label}.png", _encode_img("PNG"), "image/png"))],
        )
        assert res.status_code == 201
        body = res.json()
        assert body["damage_assessment"]["status"] == "GEMINI_LIVE"
        assert body["provisional_valuation"]["total_ai_estimated_deduction_inr"] == float(ded)
        expected_adj = round(max(0.0, body["tier1_pricing"]["predicted_base_price"] - ded), 2)
        assert body["provisional_valuation"]["provisional_adjusted_value_inr"] == expected_adj

    def test_g6_11_multiple_damage_types_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([
            (
                {"class_id": 0, "confidence": 0.80, "bbox_xyxy": [0.05, 0.1, 0.35, 0.4]},
                {"class_id": 1, "confidence": 0.72, "bbox_xyxy": [0.55, 0.5, 0.90, 0.85]},
                {"class_id": 4, "confidence": 0.89, "bbox_xyxy": [0.1, 0.6, 0.3, 0.9]},
            )
        ])

        def _builder(contents):
            parsed = json.loads(contents.split("Payload JSON:\n", 1)[1])
            return {
                "assessments": [
                    {
                        "damage_id": d["damage_id"],
                        "damage_category": d["damage_category"],
                        "estimated_severity": "moderate",
                        "visual_observations": "Clear visible surface mark.",
                        "estimated_repair_cost_min": 4000,
                        "estimated_repair_cost_max": 7000,
                        "suggested_deduction": 5000,
                        "uncertainty": "Low uncertainty.",
                        "explanation": "Distinct physical defect.",
                    }
                    for d in parsed["yolo_candidates"]
                ]
            }

        gem_svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(_builder), load_env_file=False)
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("multi.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert res["provisional_valuation"]["deduction_count_applied"] == 3
        assert res["provisional_valuation"]["total_ai_estimated_deduction_inr"] == 15000.0

    def test_g6_12_overlapping_detections_deduplicated_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([
            (
                {"class_id": 0, "confidence": 0.86, "bbox_xyxy": [0.1, 0.1, 0.6, 0.6]},
                {"class_id": 0, "confidence": 0.60, "bbox_xyxy": [0.11, 0.11, 0.59, 0.59]},
            )
        ])

        def _builder(contents):
            parsed = json.loads(contents.split("Payload JSON:\n", 1)[1])
            return {
                "assessments": [
                    {
                        "damage_id": d["damage_id"],
                        "damage_category": "dent",
                        "estimated_severity": "moderate",
                        "visual_observations": "Front dent.",
                        "estimated_repair_cost_min": 5000,
                        "estimated_repair_cost_max": 9000,
                        "suggested_deduction": 6500,
                        "uncertainty": "Possible overlap.",
                        "explanation": "Same physical panel.",
                    }
                    for d in parsed["yolo_candidates"]
                ]
            }

        gem_svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(_builder), load_env_file=False)
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("overlap.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert len(res["detection_batch"]["detections"]) == 2
        assert res["provisional_valuation"]["duplicate_suppressed_count"] == 1
        assert res["provisional_valuation"]["total_ai_estimated_deduction_inr"] == 6500.0

    def test_g6_13_low_confidence_detection_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([({"class_id": 1, "confidence": 0.27, "bbox_xyxy": [0.2, 0.2, 0.4, 0.4]},)])
        client = self._build_client(pricing_service, dmg_svc, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["side_left"])},
            files=[("images", ("lowconf.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert "Low YOLO confidence" in res["damage_assessment"]["assessments"][0]["uncertainty"]

    def test_g6_14_blurry_image_real_yolo_plus_gemini_uncertainty_e2e(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        client = self._build_client(
            pricing_service,
            DamageDetectionService(authentic_cpu_adapter),
            AiOnlyGeminiService(api_key="", load_env_file=False),
            monkeypatch,
        )
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("blurry.jpg", _degraded_jpeg(_SAMPLE_1, blur_radius=5.0), "image/jpeg"))],
        )
        assert res.status_code == 201

    def test_g6_15_dark_poor_lighting_image_e2e(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        client = self._build_client(
            pricing_service,
            DamageDetectionService(authentic_cpu_adapter),
            AiOnlyGeminiService(api_key="", load_env_file=False),
            monkeypatch,
        )
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("dark.jpg", _degraded_jpeg(_SAMPLE_1, brightness=0.2), "image/jpeg"))],
        )
        assert res.status_code == 201

    def test_g6_16_gemini_timeout_fallback_still_completes_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([({"class_id": 0, "confidence": 0.83, "bbox_xyxy": [0.1, 0.1, 0.5, 0.5]},)])

        class _TimeoutModels:
            def generate_content(self, **_kwargs):
                raise TimeoutError("504 DEADLINE_EXCEEDED")

        gem_svc = AiOnlyGeminiService(api_key="dummy", client=SimpleNamespace(models=_TimeoutModels()), load_env_file=False, max_retries=0, allow_model_fallback=False)
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("to.png", _encode_img("PNG"), "image/png"))],
        )
        assert res.status_code == 201
        body = res.json()
        assert body["damage_assessment"]["status"] == "FALLBACK_DETERMINISTIC"
        assert body["final_explanation"]["status"] == "FALLBACK_DETERMINISTIC"

    def test_g6_17_invalid_gemini_json_fallback_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([({"class_id": 2, "confidence": 0.77, "bbox_xyxy": [0.1, 0.1, 0.4, 0.4]},)])
        gem_svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(lambda _c: "NOT VALID JSON"), load_env_file=False)
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        body = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("badjson.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert body["damage_assessment"]["status"] == "FALLBACK_DETERMINISTIC"
        assert body["damage_assessment"]["parsed_valid"] is False

    def test_g6_18_excessive_repair_estimate_floors_at_zero_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([({"class_id": 0, "confidence": 0.95, "bbox_xyxy": [0.1, 0.1, 0.9, 0.9]},)])

        def _builder(contents):
            parsed = json.loads(contents.split("Payload JSON:\n", 1)[1])
            det = parsed["yolo_candidates"][0]
            return {
                "assessments": [
                    {
                        "damage_id": det["damage_id"],
                        "damage_category": "dent",
                        "estimated_severity": "severe",
                        "visual_observations": "Severe total loss dent.",
                        "estimated_repair_cost_min": 500000,
                        "estimated_repair_cost_max": 900000,
                        "suggested_deduction": 9999999,
                        "uncertainty": "Extreme damage.",
                        "explanation": "Exceeds base value.",
                    }
                ]
            }

        gem_svc = AiOnlyGeminiService(api_key="dummy", client=_fake_gemini_client_for_json(_builder), load_env_file=False)
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        body = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec(vehicle_age=15, km_driven=180000)), "views_json": json.dumps(["front"])},
            files=[("images", ("huge.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert body["provisional_valuation"]["excessive_deduction_capped"] is True
        assert body["provisional_valuation"]["provisional_adjusted_value_inr"] == 0.0

    def test_g6_19_duplicate_uploaded_images_emits_notice_e2e(self, pricing_service, monkeypatch):
        client = self._build_client(pricing_service, _make_stub_damage_svc([(), ()]), AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        same = _encode_img("PNG", color=(15, 25, 35))
        body = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front", "rear"])},
            files=[("images", ("f.png", same, "image/png")), ("images", ("r.png", same, "image/png"))],
        ).json()
        assert len(body["duplicate_image_notices"]) == 1

    def test_g6_20_oov_vehicle_complete_ai_demo_e2e(self, pricing_service, monkeypatch):
        client = self._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        body = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec(brand="Tesla", model="Model 3", fuel_type="Electric", transmission_type="Automatic"))},
        ).json()
        assert body["tier1_pricing"]["is_out_of_vocabulary"] is True
        assert body["provisional_valuation"]["provisional_adjusted_value_inr"] > 0

    def test_g6_21_perception_unavailable_with_images_e2e(self, pricing_service, monkeypatch):
        client = self._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _encode_img("PNG"), "image/png"))],
        )
        assert res.status_code == 201
        body = res.json()
        assert body["perception_available"] is False
        assert body["detection_batch"] is None

    def test_g6_22_negative_ai_estimate_in_json_rejected_and_falls_back_e2e(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([({"class_id": 0, "confidence": 0.80, "bbox_xyxy": [0.1, 0.1, 0.5, 0.5]},)])
        gem_svc = AiOnlyGeminiService(
            api_key="dummy",
            client=_fake_gemini_client_for_json(
                lambda _c: {
                    "assessments": [
                        {
                            "damage_id": "x",
                            "damage_category": "dent",
                            "estimated_severity": "minor",
                            "visual_observations": "Dent.",
                            "estimated_repair_cost_min": -100,
                            "estimated_repair_cost_max": 2000,
                            "suggested_deduction": -50,
                            "uncertainty": "None",
                            "explanation": "Invalid negative.",
                        }
                    ]
                }
            ),
            load_env_file=False,
        )
        client = self._build_client(pricing_service, dmg_svc, gem_svc, monkeypatch)
        body = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("neg.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert body["damage_assessment"]["status"] == "FALLBACK_DETERMINISTIC"
        assert body["provisional_valuation"]["total_ai_estimated_deduction_inr"] > 0.0


# =========================================================================
# Group 7: Error Handling, Security & Legacy Governance Isolation (12 tests)
# =========================================================================

class TestGroup07ErrorHandlingAndIsolation:
    def test_g7_01_unsupported_image_format_gif_422(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("bad.gif", _encode_img("GIF"), "image/gif"))],
        )
        assert res.status_code == 422

    def test_g7_02_corrupt_image_bytes_422(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("corrupt.png", b"not-a-valid-png", "image/png"))],
        )
        assert res.status_code == 422

    def test_g7_03_invalid_spec_json_syntax_422(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        assert client.post("/api/ai-demo/appraisals", data={"spec_json": "{bad"}).status_code == 422

    def test_g7_04_non_object_spec_json_422(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        assert client.post("/api/ai-demo/appraisals", data={"spec_json": "[]"}).status_code == 422

    def test_g7_05_views_json_non_array_422(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        assert client.post("/api/ai-demo/appraisals", data={"spec_json": json.dumps(_swift_spec()), "views_json": "{}"}).status_code == 422

    def test_g7_06_views_length_mismatch_422(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front", "rear"])},
            files=[("images", ("only1.png", _encode_img("PNG"), "image/png"))],
        )
        assert res.status_code == 422

    def test_g7_07_unknown_ai_demo_session_404(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        assert client.get("/api/ai-demo/appraisals/nonexistent-session").status_code == 404

    def test_g7_08_unknown_ai_demo_image_404(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        sid = client.post("/api/ai-demo/appraisals", data={"spec_json": json.dumps(_swift_spec())}).json()["session_id"]
        assert client.get(f"/api/ai-demo/appraisals/{sid}/images/missing-img").status_code == 404

    def test_g7_09_confidence_below_025_rejected_422(self, pricing_service, authentic_cpu_adapter, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(
            pricing_service, DamageDetectionService(authentic_cpu_adapter), AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch
        )
        res = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"]), "conf_threshold": "0.10"},
            files=[("images", ("f.jpg", _SAMPLE_1.read_bytes(), "image/jpeg"))],
        )
        assert res.status_code == 422

    def test_g7_10_legacy_governed_workflow_remains_strictly_409_gated(self, pricing_service, monkeypatch):
        dmg_svc = _make_stub_damage_svc([({"class_id": 0, "confidence": 0.85, "bbox_xyxy": [0.1, 0.1, 0.5, 0.5]},)])
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, dmg_svc, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        legacy_sess = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec()), "views_json": json.dumps(["front"])},
            files=[("images", ("f.png", _encode_img("PNG"), "image/png"))],
        ).json()
        assert client.post(f"/api/appraisals/sessions/{legacy_sess['session_id']}/finalize").status_code == 409

    def test_g7_11_ai_demo_session_cannot_access_legacy_route(self, pricing_service, monkeypatch):
        client = TestGroup06EndToEndAppraisals._build_client(pricing_service, None, AiOnlyGeminiService(api_key="", load_env_file=False), monkeypatch)
        sid = client.post("/api/ai-demo/appraisals", data={"spec_json": json.dumps(_swift_spec())}).json()["session_id"]
        assert client.get(f"/api/appraisals/sessions/{sid}").status_code == 404

    def test_g7_12_oversize_image_rejected(self):
        payload = _encode_img("PNG")
        with pytest.raises(ImageValidationError):
            validate_uploaded_image(payload, "too_big.png", VehicleView.FRONT, max_bytes=len(payload) - 1)
