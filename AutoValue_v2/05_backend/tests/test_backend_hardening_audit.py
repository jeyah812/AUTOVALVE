"""Targeted reliability, security, and concurrency tests for AutoValue_v2 backend hardening."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from ai_only_gemini_service import AiOnlyGeminiService, MAX_GEMINI_IMAGES_PER_CALL
from ai_only_schemas import AiDamageAssessmentItem, AiGeminiCallStatus, AiSeverityEnum
from ai_only_service import AiOnlyAppraisalService
from ai_only_valuation import calculate_provisional_valuation
from api_app import (
    MAX_IMAGES_PER_REQUEST,
    MAX_TOTAL_UPLOAD_BYTES,
    _build_optional_damage_service,
    _resolve_checkpoint_path,
    create_app,
)
from appraisal_service import AppraisalService
from damage_exceptions import CheckpointIntegrityError, CheckpointNotFoundError
from damage_schemas import (
    CarDDDamageClass,
    DamageDetection,
    DamageDetectionBatch,
    DetectionRunStatus,
    ImageInferenceResult,
    InferencePrediction,
    UploadedImage,
    VehicleView,
)
from damage_service import DamageDetectionService
from exceptions import ModelIntegrityError, ModelNotFoundError
from gemini_service import GeminiExplanationService
from human_review_service import HumanReviewService
from image_validation import validate_uploaded_image
from model_loader import clear_model_cache, load_catboost_model
from repair_service import RepairEstimationService
from review_schemas import DefectSeverityEnum, HumanReviewDecision, ReviewActionEnum
from yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER, UltralyticsYoloAdapter


_REPO_ROOT = Path(__file__).resolve().parents[3]
_CARDD_CHECKPOINT = _REPO_ROOT / "models" / "cardd_best.pt"
_COCO_BEST = _REPO_ROOT / "models" / "best.pt"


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


def _encode_png(size: tuple[int, int] = (96, 72), color: tuple[int, int, int] = (40, 90, 140)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_uploaded_image(idx: int, view: VehicleView = VehicleView.FRONT) -> UploadedImage:
    raw = _encode_png(color=((20 * idx) % 255, (50 + 15 * idx) % 255, (100 + 10 * idx) % 255))
    return validate_uploaded_image(raw, f"view_{idx}.png", vehicle_view=view)


def _make_detection(
    det_id: str,
    image: UploadedImage,
    damage_class: CarDDDamageClass = CarDDDamageClass.DENT,
    confidence: float = 0.85,
) -> DamageDetection:
    return DamageDetection(
        detection_id=det_id,
        image_id=image.image_id,
        image_reference=image.file_name,
        vehicle_view=image.vehicle_view,
        damage_class=damage_class,
        confidence=confidence,
        model_identifier=EXPECTED_CARDD_MODEL_IDENTIFIER,
        bbox_xyxy=(0.1, 0.1, 0.4, 0.4),
    )


def _make_detection_batch(images: list[UploadedImage], detections: list[DamageDetection]) -> DamageDetectionBatch:
    status = (
        DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED
        if detections
        else DetectionRunStatus.ZERO_DETECTIONS_LOGGED
    )
    return DamageDetectionBatch(status=status, detections=tuple(detections))


def _fake_gemini_client(payload_builder, prelim_text="### Preliminary\nOK", final_text="### Final\nOK"):
    class _Models:
        def generate_content(self, model, contents, config=None):
            mime = getattr(config, "response_mime_type", None) if config is not None else None
            first = contents[0] if isinstance(contents, list) else contents
            if mime == "application/json":
                raw_json = payload_builder(model, contents)
                return SimpleNamespace(text=raw_json if isinstance(raw_json, str) else json.dumps(raw_json))
            blob = first if isinstance(first, str) else str(first)
            if "provisional_adjusted_value_inr" in blob:
                return SimpleNamespace(text=final_text)
            return SimpleNamespace(text=prelim_text)

    return SimpleNamespace(models=_Models())


def _stub_damage_service(predictions_by_idx: list[tuple[InferencePrediction, ...]] | None = None) -> DamageDetectionService:
    preds_seq = list(predictions_by_idx or [])

    class _StubAdapter:
        model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
        class_names = {
            0: "dent",
            1: "scratch",
            2: "crack",
            3: "glass_shatter",
            4: "lamp_broken",
            5: "tire_flat",
        }

        def __init__(self) -> None:
            self.calls = 0

        def predict(self, image, confidence_threshold, config):
            preds = preds_seq[self.calls] if self.calls < len(preds_seq) else ()
            self.calls += 1
            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=1.5,
                predictions=preds,
            )

    return DamageDetectionService(_StubAdapter())


class TestPriority1ModelArtifactReproducibility:
    def test_relative_cardd_checkpoint_path_resolves_against_repo_root(self, monkeypatch):
        resolved = _resolve_checkpoint_path("models/cardd_best.pt")
        assert resolved == _CARDD_CHECKPOINT.resolve()
        assert resolved.is_file()

        monkeypatch.setenv("AUTOVALUE_CARDD_CHECKPOINT_PATH", "models/cardd_best.pt")
        monkeypatch.setenv("AUTOVALUE_CARDD_DEVICE", "cpu")
        svc = _build_optional_damage_service()
        assert svc is not None

    def test_missing_catboost_model_raises_not_found(self, tmp_path):
        missing = tmp_path / "does_not_exist_catboost.pkl"
        with pytest.raises(ModelNotFoundError):
            load_catboost_model(model_path=missing, verify_hash=True, force_reload=True)
        clear_model_cache()

    def test_invalid_catboost_hash_raises_integrity_error(self, tmp_path):
        corrupt = tmp_path / "corrupt_catboost.pkl"
        corrupt.write_bytes(b"tampered catboost weights bytes")
        with pytest.raises(ModelIntegrityError):
            load_catboost_model(model_path=corrupt, verify_hash=True, force_reload=True)
        clear_model_cache()

    def test_missing_and_tampered_cardd_checkpoint_fail_closed(self, tmp_path, monkeypatch):
        missing = tmp_path / "missing_cardd.pt"
        with pytest.raises(CheckpointNotFoundError):
            UltralyticsYoloAdapter(checkpoint_path=missing, device="cpu")

        tampered = tmp_path / "tampered_cardd.pt"
        tampered.write_bytes(b"not-a-valid-cardd-checkpoint")
        with pytest.raises(CheckpointIntegrityError):
            UltralyticsYoloAdapter(checkpoint_path=tampered, device="cpu")

        # Generic COCO weights must also fail SHA-256 verification cleanly.
        if _COCO_BEST.is_file():
            monkeypatch.setenv("AUTOVALUE_CARDD_CHECKPOINT_PATH", str(_COCO_BEST))
            monkeypatch.setenv("AUTOVALUE_CARDD_DEVICE", "cpu")
            assert _build_optional_damage_service() is None


class TestPriority2GeminiAssessmentHardening:
    def test_rejects_fabricated_damage_ids_even_when_count_matches(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        img = _make_uploaded_image(1)
        det = _make_detection("det-real-100", img, CarDDDamageClass.DENT)
        batch = _make_detection_batch([img], [det])

        fake = _fake_gemini_client(
            lambda _m, _c: {
                "assessments": [
                    {
                        "damage_id": "det-fabricated-999",
                        "damage_category": "dent",
                        "estimated_severity": "severe",
                        "visual_observations": "Fabricated assessment.",
                        "estimated_repair_cost_min": 50000,
                        "estimated_repair_cost_max": 70000,
                        "suggested_deduction": 60000,
                        "uncertainty": "High",
                        "explanation": "Hallucinated ID.",
                        "is_duplicate": False,
                    }
                ]
            }
        )
        svc = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=fake,
            load_env_file=False,
            retry_delay_seconds=0.0,
        )
        out = svc.assess_damage(pricing, batch, [img], perception_available=True)
        assert out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert out.parsed_valid is False
        assert len(out.assessments) == 1
        assert out.assessments[0].damage_id == "det-real-100"
        assert out.assessments[0].assessment_source == "heuristic_fallback"
        assert any("det-fabricated-999" in w for w in out.validation_warnings)

    def test_rejects_nonempty_assessments_when_yolo_found_zero_defects(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        img = _make_uploaded_image(2)
        empty_batch = _make_detection_batch([img], [])

        fake = _fake_gemini_client(
            lambda _m, _c: {
                "assessments": [
                    {
                        "damage_id": "det-phantom",
                        "damage_category": "dent",
                        "estimated_severity": "minor",
                        "visual_observations": "Phantom defect.",
                        "estimated_repair_cost_min": 1000,
                        "estimated_repair_cost_max": 2000,
                        "suggested_deduction": 1500,
                        "uncertainty": "Low",
                        "explanation": "Should be rejected.",
                        "is_duplicate": False,
                    }
                ]
            }
        )
        svc = AiOnlyGeminiService(api_key="dummy-key", model_id="gemini-3.8-flash", client=fake, load_env_file=False)
        out = svc.assess_damage(pricing, empty_batch, [img], perception_available=True)
        assert out.assessments == ()
        assert out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert out.parsed_valid is False
        assert any("zero yolo detections" in w.lower() for w in out.validation_warnings)

    def test_rejects_category_mismatch_between_gemini_and_yolo(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        img = _make_uploaded_image(3)
        det = _make_detection("det-scratch-1", img, CarDDDamageClass.SCRATCH)
        batch = _make_detection_batch([img], [det])

        fake = _fake_gemini_client(
            lambda _m, _c: {
                "assessments": [
                    {
                        "damage_id": "det-scratch-1",
                        "damage_category": "glass_shatter",
                        "estimated_severity": "severe",
                        "visual_observations": "Misclassified.",
                        "estimated_repair_cost_min": 15000,
                        "estimated_repair_cost_max": 25000,
                        "suggested_deduction": 20000,
                        "uncertainty": "High",
                        "explanation": "Wrong class.",
                        "is_duplicate": False,
                    }
                ]
            }
        )
        svc = AiOnlyGeminiService(api_key="dummy-key", model_id="gemini-3.8-flash", client=fake, load_env_file=False)
        out = svc.assess_damage(pricing, batch, [img], perception_available=True)
        assert out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert out.parsed_valid is False
        assert out.assessments[0].damage_category == CarDDDamageClass.SCRATCH
        assert out.assessments[0].assessment_source == "heuristic_fallback"
        assert any("category" in w.lower() for w in out.validation_warnings)

    @pytest.mark.parametrize(
        "dup_flag,dup_ref",
        [
            (True, None),
            (True, "det-dup-1"),
            (True, "det-nonexistent"),
        ],
    )
    def test_rejects_invalid_duplicate_of_damage_id_references(self, pricing_service, dup_flag, dup_ref):
        pricing = pricing_service.predict_base_price(_swift_spec())
        img = _make_uploaded_image(4)
        det = _make_detection("det-dup-1", img, CarDDDamageClass.DENT)
        batch = _make_detection_batch([img], [det])

        fake = _fake_gemini_client(
            lambda _m, _c: {
                "assessments": [
                    {
                        "damage_id": "det-dup-1",
                        "damage_category": "dent",
                        "estimated_severity": "minor",
                        "visual_observations": "Dent on panel.",
                        "estimated_repair_cost_min": 3000,
                        "estimated_repair_cost_max": 5000,
                        "suggested_deduction": 4000,
                        "uncertainty": "Moderate",
                        "explanation": "Invalid duplicate pointer test.",
                        "is_duplicate": dup_flag,
                        "duplicate_of_damage_id": dup_ref,
                    }
                ]
            }
        )
        svc = AiOnlyGeminiService(api_key="dummy-key", model_id="gemini-3.8-flash", client=fake, load_env_file=False)
        out = svc.assess_damage(pricing, batch, [img], perception_available=True)
        assert out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert out.parsed_valid is False
        assert out.assessments[0].assessment_source == "heuristic_fallback"

    def test_more_than_six_uploaded_images_chunks_all_batches_for_gemini(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        images = [_make_uploaded_image(i + 1) for i in range(8)]
        # Candidates exist on image #1 (batch 1) and image #7 & #8 (batch 2).
        det_1 = _make_detection("det-img-1", images[0], CarDDDamageClass.DENT)
        det_7 = _make_detection("det-img-7", images[6], CarDDDamageClass.SCRATCH)
        det_8 = _make_detection("det-img-8", images[7], CarDDDamageClass.CRACK)
        batch = _make_detection_batch(images, [det_1, det_7, det_8])

        calls_seen: list[tuple[int, list[str]]] = []

        def _payload_builder(_model, contents):
            prompt = contents[0]
            payload_json_str = prompt.split("Payload JSON:\n", 1)[1]
            payload_obj = json.loads(payload_json_str)
            chunk_imgs = payload_obj["uploaded_images"]
            chunk_cands = [c["damage_id"] for c in payload_obj["yolo_candidates"]]
            calls_seen.append((len(chunk_imgs), chunk_cands))
            assessments = []
            for det in (det_1, det_7, det_8):
                if det.detection_id in chunk_cands:
                    assessments.append(
                        {
                            "damage_id": det.detection_id,
                            "damage_category": det.damage_class.value,
                            "estimated_severity": "minor",
                            "visual_observations": f"Observed {det.damage_class.value} on photo.",
                            "estimated_repair_cost_min": 2000,
                            "estimated_repair_cost_max": 4000,
                            "suggested_deduction": 3000,
                            "uncertainty": "Moderate",
                            "explanation": "Verified via chunked visual call.",
                            "is_duplicate": False,
                        }
                    )
            return {"assessments": assessments}

        svc = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=_fake_gemini_client(_payload_builder),
            load_env_file=False,
        )
        out = svc.assess_damage(pricing, batch, images, perception_available=True)
        assert MAX_GEMINI_IMAGES_PER_CALL == 6
        assert len(calls_seen) == 2
        assert calls_seen[0] == (6, ["det-img-1"])
        assert calls_seen[1] == (2, ["det-img-7", "det-img-8"])
        assert out.status == AiGeminiCallStatus.GEMINI_LIVE
        assert out.parsed_valid is True
        assert {item.damage_id for item in out.assessments} == {"det-img-1", "det-img-7", "det-img-8"}
        assert all(item.assessment_source == "gemini_live" for item in out.assessments)

        _, valuation = calculate_provisional_valuation(pricing.predicted_base_price, out.assessments)
        assert valuation.deduction_basis == "gemini_live"
        assert valuation.has_fallback_heuristic_estimates is False

    def test_gemini_model_failover_and_full_outage_provenance(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        img = _make_uploaded_image(5)
        det = _make_detection("det-failover-1", img, CarDDDamageClass.LAMP_BROKEN)
        batch = _make_detection_batch([img], [det])

        attempted_models: list[str] = []

        class _FailoverModels:
            def generate_content(self, model, contents, config=None):
                attempted_models.append(model)
                if model == "gemini-3.8-flash":
                    raise RuntimeError("503 UNAVAILABLE")
                return SimpleNamespace(
                    text=json.dumps(
                        {
                            "assessments": [
                                {
                                    "damage_id": "det-failover-1",
                                    "damage_category": "lamp_broken",
                                    "estimated_severity": "moderate",
                                    "visual_observations": "Cracked headlamp lens.",
                                    "estimated_repair_cost_min": 4500,
                                    "estimated_repair_cost_max": 7500,
                                    "suggested_deduction": 6000,
                                    "uncertainty": "Moderate",
                                    "explanation": "Failover succeeded.",
                                    "is_duplicate": False,
                                }
                            ]
                        }
                    )
                )

        svc_failover = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=SimpleNamespace(models=_FailoverModels()),
            load_env_file=False,
            max_retries=1,
            retry_delay_seconds=0.0,
            allow_model_fallback=True,
        )
        ok_out = svc_failover.assess_damage(pricing, batch, [img], perception_available=True)
        assert ok_out.status == AiGeminiCallStatus.GEMINI_LIVE
        assert ok_out.model_used == "gemini-3.6-flash"
        assert "gemini-3.8-flash" in attempted_models

        class _TotalOutageModels:
            def generate_content(self, model, contents, config=None):
                raise RuntimeError("Total Gemini outage")

        svc_down = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=SimpleNamespace(models=_TotalOutageModels()),
            load_env_file=False,
            max_retries=1,
            retry_delay_seconds=0.0,
        )
        down_out = svc_down.assess_damage(pricing, batch, [img], perception_available=True)
        assert down_out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert down_out.assessments[0].assessment_source == "heuristic_fallback"
        _, val = calculate_provisional_valuation(pricing.predicted_base_price, down_out.assessments)
        assert val.deduction_basis == "heuristic_fallback"
        assert val.has_fallback_heuristic_estimates is True


class TestPriority3And4UploadBoundsConcurrencyAndGovernance:
    def test_oversized_single_file_and_oversized_total_requests_rejected_413(self, pricing_service):
        ai_svc = AiOnlyAppraisalService(
            pricing_service=pricing_service,
            damage_service=_stub_damage_service([]),
            ai_gemini_service=AiOnlyGeminiService(api_key="", load_env_file=False),
        )
        client = TestClient(create_app(ai_only_service=ai_svc))
        spec_json = json.dumps(_swift_spec())

        # 1. Single file > 15 MiB -> HTTP 413
        oversized_file = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (15 * 1024 * 1024 + 64))
        resp_single = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": spec_json},
            files=[("images", ("huge.png", oversized_file, "image/png"))],
        )
        assert resp_single.status_code == 413

        # Also check governed Phase 8 session endpoint enforces the same 413 bound.
        resp_gov = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": spec_json},
            files=[("images", ("huge.png", oversized_file, "image/png"))],
        )
        assert resp_gov.status_code == 413

        # 2. > MAX_IMAGES_PER_REQUEST (13 files) -> HTTP 413
        tiny_png = _encode_png()
        too_many_files = [
            ("images", (f"v{i}.png", tiny_png, "image/png"))
            for i in range(MAX_IMAGES_PER_REQUEST + 1)
        ]
        resp_count = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": spec_json},
            files=too_many_files,
        )
        assert resp_count.status_code == 413

        # 3. Total multi-file upload > MAX_TOTAL_UPLOAD_BYTES (5 x 13 MiB = 65 MiB > 60 MiB) -> HTTP 413
        chunk_13mb = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (13 * 1024 * 1024))
        oversized_batch = [
            ("images", (f"big_{i}.png", chunk_13mb, "image/png"))
            for i in range(5)
        ]
        assert 5 * len(chunk_13mb) > MAX_TOTAL_UPLOAD_BYTES
        resp_total = client.post(
            "/api/ai-demo/appraisals",
            data={"spec_json": spec_json},
            files=oversized_batch,
        )
        assert resp_total.status_code == 413

    def test_concurrent_ai_demo_requests_isolate_sessions_safely(self, pricing_service):
        ai_svc = AiOnlyAppraisalService(
            pricing_service=pricing_service,
            damage_service=_stub_damage_service([]),
            ai_gemini_service=AiOnlyGeminiService(api_key="", load_env_file=False),
        )
        app = create_app(ai_only_service=ai_svc)

        def _worker(idx: int) -> tuple[str, int]:
            with TestClient(app) as client:
                km = 20000 + idx * 5000
                png = _encode_png(color=(idx * 30, 60, 90))
                res = client.post(
                    "/api/ai-demo/appraisals",
                    data={"spec_json": json.dumps(_swift_spec(km_driven=km))},
                    files=[("images", (f"car_{idx}.png", png, "image/png"))],
                )
                assert res.status_code == 201
                body = res.json()
                sid = body["session_id"]
                fetched = client.get(f"/api/ai-demo/appraisals/{sid}")
                assert fetched.status_code == 200
                assert fetched.json()["tier1_pricing"]["features_used"]["km_driven"] == km
                return sid, km

        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(_worker, range(6)))

        assert len({sid for sid, _km in results}) == 6

    def test_session_loss_after_service_restart_returns_404(self, pricing_service):
        svc_before_restart = AiOnlyAppraisalService(
            pricing_service=pricing_service,
            damage_service=_stub_damage_service([]),
            ai_gemini_service=AiOnlyGeminiService(api_key="", load_env_file=False),
        )
        report = svc_before_restart.run_appraisal(_swift_spec(), uploaded_images=())
        app_after_restart = create_app(
            appraisal_service=AppraisalService(pricing_service=pricing_service),
            ai_only_service=AiOnlyAppraisalService(
                pricing_service=pricing_service,
                damage_service=_stub_damage_service([]),
                ai_gemini_service=AiOnlyGeminiService(api_key="", load_env_file=False),
            ),
        )
        client = TestClient(app_after_restart)
        assert client.get(f"/api/ai-demo/appraisals/{report.session_id}").status_code == 404
        assert client.get(f"/api/appraisals/sessions/{report.session_id}").status_code == 404

    def test_zero_detections_and_no_image_workflows(self, pricing_service):
        svc = AiOnlyAppraisalService(
            pricing_service=pricing_service,
            damage_service=_stub_damage_service([()]),
            ai_gemini_service=AiOnlyGeminiService(api_key="", load_env_file=False),
        )
        no_img_report = svc.run_appraisal(_swift_spec(), uploaded_images=())
        assert no_img_report.detection_batch is None
        assert no_img_report.provisional_valuation.total_ai_estimated_deduction_inr == 0.0
        assert no_img_report.provisional_valuation.deduction_basis == "none"

        zero_det_img = _make_uploaded_image(9)
        zero_det_report = svc.run_appraisal(_swift_spec(), uploaded_images=[zero_det_img])
        assert zero_det_report.detection_batch is not None
        assert zero_det_report.detection_batch.status == DetectionRunStatus.ZERO_DETECTIONS_LOGGED
        assert zero_det_report.provisional_valuation.total_ai_estimated_deduction_inr == 0.0
        assert zero_det_report.provisional_valuation.provisional_adjusted_value_inr == pytest.approx(
            zero_det_report.tier1_pricing.predicted_base_price
        )

    def test_excessive_damage_deduction_capped_at_zero(self):
        items = [
            AiDamageAssessmentItem(
                damage_id="det-cap-1",
                damage_category=CarDDDamageClass.GLASS_SHATTER,
                estimated_severity=AiSeverityEnum.SEVERE,
                visual_observations="Severe windshield & roof structural damage.",
                estimated_repair_cost_min=200000.0,
                estimated_repair_cost_max=300000.0,
                suggested_deduction=450000.0,
                uncertainty="High",
                explanation="Exceeds vehicle value.",
                assessment_source="gemini_live",
            ),
            AiDamageAssessmentItem(
                damage_id="det-cap-2",
                damage_category=CarDDDamageClass.DENT,
                estimated_severity=AiSeverityEnum.SEVERE,
                visual_observations="Major frame dent.",
                estimated_repair_cost_min=150000.0,
                estimated_repair_cost_max=250000.0,
                suggested_deduction=350000.0,
                uncertainty="High",
                explanation="Exceeds vehicle value.",
                assessment_source="gemini_live",
            ),
        ]
        _, val = calculate_provisional_valuation(predicted_base_price_inr=500000.0, assessments=items)
        assert val.total_ai_estimated_deduction_inr == 800000.0
        assert val.provisional_adjusted_value_inr == 0.0
        assert val.excessive_deduction_capped is True
        assert val.deduction_basis == "gemini_live"



class TestPhase112TargetedCorrections:
    def test_cross_batch_duplicate_reference_is_accepted_and_deduplicated(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        images = [_make_uploaded_image(i + 1) for i in range(8)]
        det_1 = _make_detection("det-b1-1", images[0], CarDDDamageClass.DENT)
        det_7 = _make_detection("det-b2-7", images[6], CarDDDamageClass.DENT)
        batch = _make_detection_batch(images, [det_1, det_7])

        def _payload_builder(_model, contents):
            payload_obj = json.loads(contents[0].split("Payload JSON:\n", 1)[1])
            cands = {c["damage_id"] for c in payload_obj["yolo_candidates"]}
            items = []
            if "det-b1-1" in cands:
                items.append(
                    {
                        "damage_id": "det-b1-1",
                        "damage_category": "dent",
                        "estimated_severity": "moderate",
                        "visual_observations": "Front fender dent primary view.",
                        "estimated_repair_cost_min": 6000,
                        "estimated_repair_cost_max": 10000,
                        "suggested_deduction": 8000,
                        "uncertainty": "Low",
                        "explanation": "Primary defect.",
                        "is_duplicate": False,
                    }
                )
            if "det-b2-7" in cands:
                items.append(
                    {
                        "damage_id": "det-b2-7",
                        "damage_category": "dent",
                        "estimated_severity": "moderate",
                        "visual_observations": "Same dent seen from rear-quarter batch 2.",
                        "estimated_repair_cost_min": 6000,
                        "estimated_repair_cost_max": 10000,
                        "suggested_deduction": 8000,
                        "uncertainty": "Moderate",
                        "explanation": "Cross-batch duplicate of det-b1-1.",
                        "is_duplicate": True,
                        "duplicate_of_damage_id": "det-b1-1",
                    }
                )
            return {"assessments": items}

        svc = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=_fake_gemini_client(_payload_builder),
            load_env_file=False,
        )
        out = svc.assess_damage(pricing, batch, images, perception_available=True)
        assert out.status == AiGeminiCallStatus.GEMINI_LIVE
        assert out.parsed_valid is True
        by_id = {item.damage_id: item for item in out.assessments}
        assert by_id["det-b2-7"].is_duplicate is True
        assert by_id["det-b2-7"].duplicate_of_damage_id == "det-b1-1"

        deduped, val = calculate_provisional_valuation(pricing.predicted_base_price, out.assessments)
        deduped_map = {item.damage_id: item for item in deduped}
        assert deduped_map["det-b1-1"].deduction_counted is True
        assert deduped_map["det-b2-7"].deduction_counted is False
        assert val.total_ai_estimated_deduction_inr == 8000.0
        assert val.duplicate_suppressed_count == 1

    def test_intra_batch_and_cross_batch_cyclic_duplicates_rejected(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())

        # 1. Intra-batch cycle: A -> B -> A
        img1 = _make_uploaded_image(1)
        det_a = _make_detection("det-cyc-a", img1, CarDDDamageClass.DENT)
        det_b = _make_detection("det-cyc-b", img1, CarDDDamageClass.DENT)
        intra_batch = _make_detection_batch([img1], [det_a, det_b])
        fake_intra = _fake_gemini_client(
            lambda _m, _c: {
                "assessments": [
                    {
                        "damage_id": "det-cyc-a",
                        "damage_category": "dent",
                        "estimated_severity": "minor",
                        "visual_observations": "A",
                        "estimated_repair_cost_min": 2000,
                        "estimated_repair_cost_max": 3000,
                        "suggested_deduction": 2500,
                        "uncertainty": "Moderate",
                        "explanation": "Points to B",
                        "is_duplicate": True,
                        "duplicate_of_damage_id": "det-cyc-b",
                    },
                    {
                        "damage_id": "det-cyc-b",
                        "damage_category": "dent",
                        "estimated_severity": "minor",
                        "visual_observations": "B",
                        "estimated_repair_cost_min": 2000,
                        "estimated_repair_cost_max": 3000,
                        "suggested_deduction": 2500,
                        "uncertainty": "Moderate",
                        "explanation": "Points to A",
                        "is_duplicate": True,
                        "duplicate_of_damage_id": "det-cyc-a",
                    },
                ]
            }
        )
        svc_intra = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=fake_intra,
            load_env_file=False,
        )
        intra_out = svc_intra.assess_damage(pricing, intra_batch, [img1], perception_available=True)
        assert intra_out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert intra_out.parsed_valid is False
        assert any("cyclic" in w.lower() for w in intra_out.validation_warnings)

        # 2. Cross-batch cycle across 8 images: batch 1 det-1 -> det-7, batch 2 det-7 -> det-1
        images = [_make_uploaded_image(i + 10) for i in range(8)]
        det_c1 = _make_detection("det-cross-1", images[0], CarDDDamageClass.SCRATCH)
        det_c7 = _make_detection("det-cross-7", images[6], CarDDDamageClass.SCRATCH)
        cross_batch = _make_detection_batch(images, [det_c1, det_c7])

        def _cross_cycle_builder(_model, contents):
            payload_obj = json.loads(contents[0].split("Payload JSON:\n", 1)[1])
            cands = {c["damage_id"] for c in payload_obj["yolo_candidates"]}
            if "det-cross-1" in cands:
                return {
                    "assessments": [
                        {
                            "damage_id": "det-cross-1",
                            "damage_category": "scratch",
                            "estimated_severity": "minor",
                            "visual_observations": "Batch 1",
                            "estimated_repair_cost_min": 1500,
                            "estimated_repair_cost_max": 3000,
                            "suggested_deduction": 2000,
                            "uncertainty": "Low",
                            "explanation": "Points to batch 2",
                            "is_duplicate": True,
                            "duplicate_of_damage_id": "det-cross-7",
                        }
                    ]
                }
            return {
                "assessments": [
                    {
                        "damage_id": "det-cross-7",
                        "damage_category": "scratch",
                        "estimated_severity": "minor",
                        "visual_observations": "Batch 2",
                        "estimated_repair_cost_min": 1500,
                        "estimated_repair_cost_max": 3000,
                        "suggested_deduction": 2000,
                        "uncertainty": "Low",
                        "explanation": "Points back to batch 1",
                        "is_duplicate": True,
                        "duplicate_of_damage_id": "det-cross-1",
                    }
                ]
            }

        svc_cross = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=_fake_gemini_client(_cross_cycle_builder),
            load_env_file=False,
        )
        cross_out = svc_cross.assess_damage(pricing, cross_batch, images, perception_available=True)
        assert cross_out.status == AiGeminiCallStatus.FALLBACK_DETERMINISTIC
        assert cross_out.parsed_valid is False
        assert all(item.assessment_source == "heuristic_fallback" for item in cross_out.assessments)
        assert all(item.is_duplicate is False for item in cross_out.assessments)
        assert any("cyclic" in w.lower() for w in cross_out.validation_warnings)

    def test_mixed_fallback_explanation_preserves_provenance(self, pricing_service):
        pricing = pricing_service.predict_base_price(_swift_spec())
        img = _make_uploaded_image(20)
        det_live = _make_detection("det-mix-live", img, CarDDDamageClass.DENT)
        det_omit = _make_detection("det-mix-omit", img, CarDDDamageClass.SCRATCH)
        batch = _make_detection_batch([img], [det_live, det_omit])

        captured_final_payloads: list[dict] = []

        class _MixedModels:
            def generate_content(self, model, contents, config=None):
                mime = getattr(config, "response_mime_type", None) if config is not None else None
                if mime == "application/json":
                    return SimpleNamespace(
                        text=json.dumps(
                            {
                                "assessments": [
                                    {
                                        "damage_id": "det-mix-live",
                                        "damage_category": "dent",
                                        "estimated_severity": "moderate",
                                        "visual_observations": "Clear dent on fender.",
                                        "estimated_repair_cost_min": 5000,
                                        "estimated_repair_cost_max": 8000,
                                        "suggested_deduction": 6500,
                                        "uncertainty": "Low",
                                        "explanation": "Live Gemini observation.",
                                        "is_duplicate": False,
                                    }
                                ]
                            }
                        )
                    )
                captured_final_payloads.append(json.loads(contents))
                return SimpleNamespace(text="### Final\nMixed deduction breakdown.")

        svc_live_final = AiOnlyGeminiService(
            api_key="dummy-key",
            model_id="gemini-3.8-flash",
            client=SimpleNamespace(models=_MixedModels()),
            load_env_file=False,
        )
        assess_batch = svc_live_final.assess_damage(pricing, batch, [img], perception_available=True)
        deduped, val = calculate_provisional_valuation(pricing.predicted_base_price, assess_batch.assessments)
        updated_batch = assess_batch.model_copy(update={"assessments": deduped})

        assert val.deduction_basis == "mixed"
        assert val.has_fallback_heuristic_estimates is True
        assert any("mixed deduction basis" in n.lower() for n in val.validation_notes)
        assert any("non-empirical" in n.lower() for n in val.validation_notes)

        svc_live_final.generate_final_explanation(pricing, batch, updated_batch, val)
        assert len(captured_final_payloads) == 1
        assert captured_final_payloads[0]["deduction_basis"] == "mixed"
        assert captured_final_payloads[0]["has_fallback_heuristic_estimates"] is True
        sources = {d["damage_id"]: d["assessment_source"] for d in captured_final_payloads[0]["assessed_defects"]}
        assert sources == {"det-mix-live": "gemini_live", "det-mix-omit": "heuristic_fallback"}

        # Fallback final narrative must also explicitly identify mixed basis & heuristic items
        svc_fallback_final = AiOnlyGeminiService(api_key="", load_env_file=False)
        fallback_narrative = svc_fallback_final.generate_final_explanation(pricing, batch, updated_batch, val)
        assert "mixed" in fallback_narrative.markdown.lower()
        assert "heuristic_fallback" in fallback_narrative.markdown
        assert "non-verified" in fallback_narrative.markdown.lower()

    def test_concurrent_governed_sessions_and_shared_session_locking(self, pricing_service):
        preds = [
            (
                InferencePrediction(
                    class_id=0,
                    confidence=0.88,
                    bbox_xyxy=(0.1, 0.1, 0.4, 0.4),
                ),
            )
            for _ in range(20)
        ]
        review_svc = HumanReviewService()
        appraisal_svc = AppraisalService(
            pricing_service=pricing_service,
            damage_service=_stub_damage_service(preds),
            review_service=review_svc,
            repair_service=RepairEstimationService(),
            gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
        )
        app = create_app(appraisal_service=appraisal_svc)

        def _full_governed_flow(idx: int) -> tuple[str, int, str]:
            with TestClient(app) as client:
                km = 15000 + idx * 3000
                png = _encode_png(color=((idx * 35) % 255, 80, 120))
                created = client.post(
                    "/api/appraisals/sessions",
                    data={"spec_json": json.dumps(_swift_spec(km_driven=km))},
                    files=[("images", (f"gov_{idx}.png", png, "image/png"))],
                )
                assert created.status_code == 201
                body = created.json()
                sid = body["session_id"]
                det_id = body["pending_detection_ids"][0]

                # Premature finalize must still be blocked (HTTP 409)
                assert client.post(f"/api/appraisals/sessions/{sid}/finalize").status_code == 409

                reviewed = client.post(
                    f"/api/appraisals/sessions/{sid}/review",
                    json={
                        "decisions": [
                            {
                                "detection_id": det_id,
                                "action": "CONFIRMED",
                                "severity": "moderate",
                            }
                        ],
                        "manual_defects": [],
                        "confirm_undamaged": False,
                        "reviewer_id": f"reviewer_{idx}",
                    },
                )
                assert reviewed.status_code == 200
                finalized = client.post(f"/api/appraisals/sessions/{sid}/finalize")
                assert finalized.status_code == 200
                report = finalized.json()
                assert report["session_id"] == sid
                assert report["tier1_pricing"]["features_used"]["km_driven"] == km
                assert report["confirmed_yolo_defects_count"] == 1
                assert report["tier3_repair_estimate"]["status"] == "Repair estimate unavailable"
                return sid, km, report["tier3_repair_estimate"]["status"]

        with ThreadPoolExecutor(max_workers=6) as pool:
            outputs = list(pool.map(_full_governed_flow, range(6)))

        assert len({sid for sid, _km, _st in outputs}) == 6

        # Simultaneous contention on a SINGLE session: repeated reads + review updates
        shared_png = _make_uploaded_image(99)
        shared_session = appraisal_svc.start_session(_swift_spec(), uploaded_images=[shared_png])
        shared_det_id = shared_session.pending_detection_ids[0]

        def _contend(worker_idx: int) -> str:
            if worker_idx % 2 == 0:
                res = appraisal_svc.submit_review(
                    session_id=shared_session.session_id,
                    decisions=[
                        HumanReviewDecision(
                            detection_id=shared_det_id,
                            action=ReviewActionEnum.CONFIRMED,
                            severity=DefectSeverityEnum.MINOR,
                        )
                    ],
                    reviewer_id=f"contender_{worker_idx}",
                )
                return res.review_status.value
            state = appraisal_svc.get_session_state(shared_session.session_id)
            return state["session"].session_id

        with ThreadPoolExecutor(max_workers=6) as pool:
            contend_results = list(pool.map(_contend, range(8)))

        assert len(contend_results) == 8
        final_report = appraisal_svc.finalize_appraisal(shared_session.session_id)
        assert final_report.confirmed_yolo_defects_count == 1

    def test_dependency_manifest_is_present_and_pinned(self):
        req_path = Path(__file__).resolve().parents[1] / "requirements.txt"
        assert req_path.is_file()
        lines = [
            line.strip()
            for line in req_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        assert len(lines) >= 15
        for line in lines:
            assert "==" in line
            assert not line.endswith("==")
        joined = "\n".join(lines).lower()
        for expected in ("fastapi==", "pydantic==", "catboost==", "ultralytics==", "google-genai==", "anyio=="):
            assert expected in joined
        assert "catboost_price_model.pkl" not in joined
        assert "cardd_best.pt" not in joined
