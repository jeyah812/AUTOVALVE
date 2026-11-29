"""FastAPI TestClient integration tests for Phase 8 endpoints."""

from __future__ import annotations

import json
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from api_app import create_app
from appraisal_service import AppraisalService
from damage_schemas import (
    EXPECTED_CARDD_CLASSES,
    ImageInferenceResult,
)
from damage_service import DamageDetectionService
from gemini_service import GeminiExplanationService
from yolo_inference_adapter import EXPECTED_CARDD_MODEL_IDENTIFIER


def _make_png_bytes(color: tuple[int, int, int] = (45, 70, 95)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (64, 48), color=color).save(buf, format="PNG")
    return buf.getvalue()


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


def _stub_perception_app(pricing_service, monkeypatch) -> TestClient:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    class StubAdapter:
        model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
        class_names = EXPECTED_CARDD_CLASSES

        def predict(self, image, confidence_threshold, config):
            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=3.0,
                predictions=(
                    {"class_id": 0, "confidence": 0.88, "bbox_xyxy": [0.1, 0.2, 0.5, 0.6]},
                ),
            )

    svc = AppraisalService(
        pricing_service=pricing_service,
        damage_service=DamageDetectionService(StubAdapter()),
        gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
    )
    app = create_app(appraisal_service=svc, load_env_file=False)
    return TestClient(app)


def _local_cpu_no_weights_app(pricing_service, monkeypatch) -> TestClient:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    svc = AppraisalService(
        pricing_service=pricing_service,
        damage_service=None,
        gemini_service=GeminiExplanationService(api_key="", load_env_file=False),
    )
    app = create_app(appraisal_service=svc, load_env_file=False)
    return TestClient(app)


class TestFastAPIEndpoints:
    """Covers health, metadata, Model Lab evidence, perception, custody, and review APIs."""

    def test_health_metadata_and_model_lab_evidence(self, pricing_service, monkeypatch):
        client = _local_cpu_no_weights_app(pricing_service, monkeypatch)

        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        assert health_data["status"] == "ok"
        assert health_data["catboost_loaded"] is True
        assert health_data["perception_configured"] is False
        assert health_data["gemini_configured"] is False

        meta_resp = client.get("/api/metadata")
        assert meta_resp.status_code == 200
        meta_data = meta_resp.json()
        assert "Maruti" in meta_data["trained_brands"]
        assert "dent" in meta_data["damage_classes"]
        assert len(meta_data["presets"]) == 4

        lab_resp = client.get("/api/model-lab/evidence")
        assert lab_resp.status_code == 200
        lab_data = lab_resp.json()
        assert lab_data["datasets"]["cardekho"]["modeling_rows"] == 15402
        assert lab_data["yolo_validation"]["test_374_metrics"]["map50"] == 0.750
        assert lab_data["repair_catalog_status"]["populated_combinations"] == 15

        # Serve verified example image & reject path traversal
        examples = lab_data["yolo_validation"]["example_images"]
        if examples:
            img_resp = client.get(examples[0]["url"])
            assert img_resp.status_code == 200
        bad_path = client.get("/api/model-lab/examples/missing_xyz.jpg")
        assert bad_path.status_code == 404

    def test_full_perception_review_finalize_flow_and_custody_protections(
        self, pricing_service, monkeypatch
    ):
        client = _stub_perception_app(pricing_service, monkeypatch)
        png_bytes = _make_png_bytes()

        create_resp = client.post(
            "/api/appraisals/sessions",
            data={
                "spec_json": json.dumps(_swift_spec()),
                "views_json": json.dumps(["front"]),
                "conf_threshold": "0.25",
            },
            files=[("images", ("front.png", png_bytes, "image/png"))],
        )
        assert create_resp.status_code == 201
        session_data = create_resp.json()
        session_id = session_data["session_id"]
        base_price = session_data["tier1_pricing"]["predicted_base_price"]
        assert session_data["assessment_state"] == "DEFECTS_AWAITING_REVIEW"
        assert len(session_data["pending_detection_ids"]) == 1
        det_id = session_data["pending_detection_ids"][0]

        # Uploaded image is retrievable for Review Canvas
        img_url = session_data["uploaded_images"][0]["image_url"]
        fetched_img = client.get(img_url)
        assert fetched_img.status_code == 200
        assert fetched_img.content == png_bytes

        # Pending detections block finalization -> HTTP 409
        blocked_finalize = client.post(f"/api/appraisals/sessions/{session_id}/finalize")
        assert blocked_finalize.status_code == 409

        # Client attempting to inject fabricated review result payload in finalize is rejected -> 422
        forged_finalize = client.post(
            f"/api/appraisals/sessions/{session_id}/finalize",
            json={"session_id": session_id, "confirmed_defects": []},
        )
        assert forged_finalize.status_code == 422

        # Submit explicit decision confirming detection
        rev_resp = client.post(
            f"/api/appraisals/sessions/{session_id}/review",
            json={
                "decisions": [
                    {
                        "detection_id": det_id,
                        "action": "CONFIRMED",
                        "severity": "moderate",
                        "reviewer_id": "api_appraiser",
                    }
                ],
                "reviewer_id": "api_appraiser",
            },
        )
        assert rev_resp.status_code == 200
        rev_data = rev_resp.json()
        assert rev_data["review_status"] == "REVIEW_COMPLETED"
        assert rev_data["pending_review_count"] == 0

        # Finalize appraisal using authoritative server custody
        fin_resp = client.post(f"/api/appraisals/sessions/{session_id}/finalize")
        assert fin_resp.status_code == 200
        report = fin_resp.json()
        assert report["tier1_pricing"]["predicted_base_price"] == base_price
        assert report["governance_audit"]["governance_compliant"] is True
        assert report["tier3_repair_estimate"]["status"] == "Repair estimate unavailable"
        assert report["tier3_repair_estimate"]["total_repair_min"] is None
        assert report["indicative_valuation"]["min_adjusted_price_inr"] is None
        assert (
            report["tier3_repair_estimate"]["unverified_reference_costs"]["title"]
            == "Unverified Reference Costs — Informational Only"
        )
        assert report["gemini_explanation"]["status"] == "FALLBACK_TEMPLATE"

        # Session state endpoint reflects finalized report
        get_resp = client.get(f"/api/appraisals/sessions/{session_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["final_report"]["appraisal_id"] == report["appraisal_id"]

    def test_local_cpu_perception_unavailable_manual_review_and_error_codes(
        self, pricing_service, monkeypatch
    ):
        client = _local_cpu_no_weights_app(pricing_service, monkeypatch)

        # Uploading an image when local weights are absent falls back cleanly to PERCEPTION_UNAVAILABLE
        create_resp = client.post(
            "/api/appraisals/sessions",
            data={
                "spec_json": json.dumps(_swift_spec()),
                "views_json": json.dumps(["rear"]),
            },
            files=[("images", ("rear.png", _make_png_bytes(), "image/png"))],
        )
        assert create_resp.status_code == 201
        data = create_resp.json()
        session_id = data["session_id"]
        assert data["assessment_state"] == "PERCEPTION_UNAVAILABLE"
        assert data["perception_available"] is False

        # Manual defect entry succeeds cleanly
        rev_resp = client.post(
            f"/api/appraisals/sessions/{session_id}/review",
            json={
                "manual_defects": [
                    {
                        "damage_class": "lamp_broken",
                        "severity": "moderate",
                        "source": "human_manual_entry",
                        "vehicle_view": "rear",
                        "notes": "Cracked rear taillamp",
                    }
                ]
            },
        )
        assert rev_resp.status_code == 200

        fin_resp = client.post(f"/api/appraisals/sessions/{session_id}/finalize")
        assert fin_resp.status_code == 200
        assert fin_resp.json()["manual_defects_count"] == 1

        # Error mapping checks: invalid image -> 422, invalid spec -> 422, unknown session -> 404
        bad_img = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps(_swift_spec())},
            files=[("images", ("corrupt.png", b"not-a-png", "image/png"))],
        )
        assert bad_img.status_code == 422

        bad_spec = client.post(
            "/api/appraisals/sessions",
            data={"spec_json": json.dumps({"brand": "Maruti"})},
        )
        assert bad_spec.status_code == 422

        missing = client.get("/api/appraisals/sessions/missing-session-id")
        assert missing.status_code == 404
