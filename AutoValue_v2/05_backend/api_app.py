"""FastAPI REST layer exposing AutoValue v2 Phase 6-8 services."""

from __future__ import annotations

import csv
import functools
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

import anyio
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

try:
    from .ai_only_gemini_service import AiOnlyGeminiService
    from .ai_only_schemas import AiOnlyAppraisalReport
    from .ai_only_service import AiOnlyAppraisalService
    from .appraisal_schemas import FinalAppraisalReport
    from .appraisal_service import AppraisalService
    from .damage_exceptions import (
        CheckpointIntegrityError,
        CheckpointNotFoundError,
        ImageValidationError,
        InferenceBackendError,
        TaxonomyMismatchError,
    )
    from .damage_schemas import CarDDDamageClass, UploadedImage, VehicleView
    from .damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from .exceptions import InvalidSpecificationError, PricingEngineError
    from .gemini_service import GeminiExplanationService
    from .image_validation import MAX_IMAGE_BYTES, validate_uploaded_image
    from .model_loader import EXPECTED_CATBOOST_SHA256
    from .pricing_service import PricingService
    from .repair_service import RepairEstimationService
    from .review_exceptions import (
        GovernanceViolationError,
        InvalidReviewDecisionError,
        ReviewSessionNotFoundError,
        UnknownDetectionError,
        UnreviewedDetectionsPendingError,
    )
    from .review_schemas import (
        ConfirmedDefect,
        DefectSeverityEnum,
        HumanReviewDecision,
        HumanReviewResult,
    )
    from .schemas import TRAINED_BRANDS, TRAINED_MODELS, VehicleSpecification
    from .yolo_inference_adapter import (
        EXPECTED_CARDD_MODEL_IDENTIFIER,
        EXPECTED_CARDD_SHA256,
        UltralyticsYoloAdapter,
    )
except ImportError:
    from ai_only_gemini_service import AiOnlyGeminiService
    from ai_only_schemas import AiOnlyAppraisalReport
    from ai_only_service import AiOnlyAppraisalService
    from appraisal_schemas import FinalAppraisalReport
    from appraisal_service import AppraisalService
    from damage_exceptions import (
        CheckpointIntegrityError,
        CheckpointNotFoundError,
        ImageValidationError,
        InferenceBackendError,
        TaxonomyMismatchError,
    )
    from damage_schemas import CarDDDamageClass, UploadedImage, VehicleView
    from damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from exceptions import InvalidSpecificationError, PricingEngineError
    from gemini_service import GeminiExplanationService
    from image_validation import MAX_IMAGE_BYTES, validate_uploaded_image
    from model_loader import EXPECTED_CATBOOST_SHA256
    from pricing_service import PricingService
    from repair_service import RepairEstimationService
    from review_exceptions import (
        GovernanceViolationError,
        InvalidReviewDecisionError,
        ReviewSessionNotFoundError,
        UnknownDetectionError,
        UnreviewedDetectionsPendingError,
    )
    from review_schemas import (
        ConfirmedDefect,
        DefectSeverityEnum,
        HumanReviewDecision,
        HumanReviewResult,
    )
    from schemas import TRAINED_BRANDS, TRAINED_MODELS, VehicleSpecification
    from yolo_inference_adapter import (
        EXPECTED_CARDD_MODEL_IDENTIFIER,
        EXPECTED_CARDD_SHA256,
        UltralyticsYoloAdapter,
    )


_EXAMPLES_DIR = (
    Path(__file__).resolve().parent.parent
    / "03_model_validation"
    / "YOLO_PREDICTION_EXAMPLES"
)
_CATBOOST_TESTS_CSV = (
    Path(__file__).resolve().parent.parent
    / "03_model_validation"
    / "CATBOOST_PREDICTION_TESTS.csv"
)

_PRESETS: tuple[dict[str, Any], ...] = (
    {
        "label": "Maruti Swift VXI (Mass-Market Hatchback)",
        "spec": {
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
    },
    {
        "label": "Hyundai i20 Asta (Missing Technical Specs -> Median Imputed)",
        "spec": {
            "brand": "Hyundai",
            "model": "i20",
            "vehicle_age": 4,
            "km_driven": 25000,
            "seller_type": "Dealer",
            "fuel_type": "Diesel",
            "transmission_type": "Manual",
        },
    },
    {
        "label": "Toyota Fortuner 4x2 AT (Body-on-Frame SUV)",
        "spec": {
            "brand": "Toyota",
            "model": "Fortuner",
            "vehicle_age": 5,
            "km_driven": 60000,
            "seller_type": "Dealer",
            "fuel_type": "Diesel",
            "transmission_type": "Automatic",
            "mileage": 14.2,
            "engine": 2755.0,
            "max_power": 174.5,
            "seats": 7.0,
        },
    },
    {
        "label": "Tesla Model 3 (OOV Unseen Brand/Model Advisory)",
        "spec": {
            "brand": "Tesla",
            "model": "Model 3",
            "vehicle_age": 2,
            "km_driven": 15000,
            "seller_type": "Individual",
            "fuel_type": "Electric",
            "transmission_type": "Automatic",
            "mileage": 15.0,
            "engine": 1000.0,
            "max_power": 283.0,
            "seats": 5.0,
        },
    },
)


class ReviewSubmissionRequest(BaseModel):
    """JSON body accepted by POST /api/appraisals/sessions/{session_id}/review."""

    model_config = ConfigDict(extra="forbid")

    decisions: list[HumanReviewDecision] = Field(default_factory=list)
    manual_defects: list[ConfirmedDefect] = Field(default_factory=list)
    confirm_undamaged: bool = False
    reviewer_id: str = Field(default="appraiser_default", min_length=1)


_LOGGER = logging.getLogger("autovalue.api")
MAX_IMAGES_PER_REQUEST = 12
MAX_TOTAL_UPLOAD_BYTES = 60 * 1024 * 1024
_UPLOAD_CHUNK_BYTES = 65536


def _get_allowed_origins() -> list[str]:
    raw = os.environ.get(
        "AUTOVALUE_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:5173"]


def _resolve_checkpoint_path(raw_path: str) -> Path:
    candidate = Path(raw_path)
    if candidate.is_file():
        return candidate.resolve()
    if candidate.is_absolute():
        return candidate
    repo_relative = Path(__file__).resolve().parents[2] / candidate
    if repo_relative.is_file():
        return repo_relative.resolve()
    return candidate


def _build_optional_damage_service() -> Optional[DamageDetectionService]:
    checkpoint_path = os.environ.get("AUTOVALUE_CARDD_CHECKPOINT_PATH", "").strip()
    if not checkpoint_path:
        return None
    resolved_path = _resolve_checkpoint_path(checkpoint_path)
    device = os.environ.get("AUTOVALUE_CARDD_DEVICE", "cpu").strip() or "cpu"
    try:
        adapter = UltralyticsYoloAdapter(checkpoint_path=resolved_path, device=device)
        return DamageDetectionService(adapter)
    except (
        CheckpointNotFoundError,
        CheckpointIntegrityError,
        TaxonomyMismatchError,
        InferenceBackendError,
    ) as exc:
        _LOGGER.warning("CarDD perception disabled during startup: %s", exc)
        return None


async def _read_upload_bounded(
    upload: UploadFile,
    max_file_bytes: int,
    remaining_request_bytes: int,
) -> bytes:
    """Read an uploaded file in chunks and abort before buffering oversized payloads."""
    if upload.size is not None:
        if upload.size > max_file_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file '{upload.filename}' exceeds {max_file_bytes} byte limit.",
            )
        if upload.size > remaining_request_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Total request upload exceeds {MAX_TOTAL_UPLOAD_BYTES} byte limit.",
            )

    chunks: list[bytes] = []
    file_total = 0
    while True:
        chunk = await upload.read(_UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        file_total += len(chunk)
        if file_total > max_file_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file '{upload.filename}' exceeds {max_file_bytes} byte limit.",
            )
        if file_total > remaining_request_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Total request upload exceeds {MAX_TOTAL_UPLOAD_BYTES} byte limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def _parse_and_ingest_uploads(
    request: Request,
    spec_json: str,
    views_json: str,
    images: list[UploadFile],
    max_file_bytes: int = MAX_IMAGE_BYTES,
    max_total_bytes: int = MAX_TOTAL_UPLOAD_BYTES,
    max_images: int = MAX_IMAGES_PER_REQUEST,
) -> tuple[dict[str, Any], list[UploadedImage]]:
    """Validate request-level size, JSON fields, and bounded file streams before processing."""
    content_length_raw = request.headers.get("content-length")
    if content_length_raw is not None:
        try:
            content_length = int(content_length_raw)
        except ValueError:
            content_length = -1
        # Allow 2 MiB overhead for multipart boundaries and form fields
        if content_length > max_total_bytes + 2 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail=f"Request Content-Length exceeds maximum {max_total_bytes} byte upload limit.",
            )

    if len(images) > max_images:
        raise HTTPException(
            status_code=413,
            detail=f"Too many uploaded images ({len(images)}); maximum allowed is {max_images}.",
        )

    try:
        raw_spec = json.loads(spec_json)
        if not isinstance(raw_spec, dict):
            raise InvalidSpecificationError("spec_json must encode a JSON object.")
    except json.JSONDecodeError as exc:
        raise InvalidSpecificationError(f"Invalid spec_json payload: {exc}") from exc

    try:
        raw_views = json.loads(views_json)
        if not isinstance(raw_views, list):
            raise ImageValidationError("views_json must encode a JSON array.")
    except json.JSONDecodeError as exc:
        raise ImageValidationError(f"Invalid views_json payload: {exc}") from exc

    if raw_views and len(raw_views) != len(images):
        raise ImageValidationError(
            "Length of views_json must match the number of uploaded images when supplied."
        )

    uploaded: list[UploadedImage] = []
    remaining_bytes = max_total_bytes
    for idx, upload in enumerate(images):
        payload = await _read_upload_bounded(
            upload=upload,
            max_file_bytes=max_file_bytes,
            remaining_request_bytes=remaining_bytes,
        )
        remaining_bytes -= len(payload)
        view_val = raw_views[idx] if idx < len(raw_views) else VehicleView.UNSPECIFIED.value
        uploaded.append(
            validate_uploaded_image(
                image_bytes=payload,
                file_name=upload.filename or f"upload_{idx}.png",
                vehicle_view=view_val,
                mime_type=upload.content_type,
            )
        )

    return raw_spec, uploaded


def _serialize_session_payload(state: dict[str, Any]) -> dict[str, Any]:
    session = state["session"]
    session_id = session.session_id
    uploaded = [
        {
            "image_id": img.image_id,
            "file_name": img.file_name,
            "mime_type": img.mime_type,
            "width": img.width,
            "height": img.height,
            "vehicle_view": img.vehicle_view.value,
            "sha256_hash": img.sha256_hash,
            "image_url": f"/api/appraisals/sessions/{session_id}/images/{img.image_id}",
        }
        for img in session.uploaded_images
    ]
    return {
        "session_id": session_id,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
        "review_status": session.review_status.value,
        "assessment_state": session.assessment_state.value,
        "perception_available": state["perception_available"],
        "cardd_model_identifier": state["cardd_model_identifier"],
        "tier1_pricing": state["pricing_response"].model_dump(mode="json"),
        "uploaded_images": uploaded,
        "duplicate_image_notices": [
            n.model_dump(mode="json") for n in session.duplicate_image_notices
        ],
        "detection_batch": (
            session.detection_batch.model_dump(mode="json")
            if session.detection_batch is not None
            else None
        ),
        "pending_detection_ids": list(session.pending_detection_ids),
        "latest_result": (
            state["latest_result"].model_dump(mode="json")
            if state["latest_result"] is not None
            else None
        ),
        "final_report": (
            state["final_report"].model_dump(mode="json")
            if state["final_report"] is not None
            else None
        ),
    }


def _load_catboost_sample_tests() -> list[dict[str, Any]]:
    if not _CATBOOST_TESTS_CSV.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with _CATBOOST_TESTS_CSV.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader):
            if idx >= 12:
                break
            rows.append(dict(row))
    return rows


def create_app(
    appraisal_service: Optional[AppraisalService] = None,
    load_env_file: bool = True,
    ai_only_service: Optional[AiOnlyAppraisalService] = None,
) -> FastAPI:
    """Construct the FastAPI application with configurable service injection."""
    if load_env_file and load_dotenv is not None:
        load_dotenv(override=False)

    if appraisal_service is None:
        catboost_model_path = (
            Path(__file__).resolve().parents[2] / "models" / "catboost_price_model.pkl"
        )
        pricing_svc = PricingService(
            model_path=str(catboost_model_path),
            verify_hash=True,
        )
        damage_svc = _build_optional_damage_service()
        repair_svc = RepairEstimationService()
        gemini_svc = GeminiExplanationService(load_env_file=load_env_file)
        appraisal_svc = AppraisalService(
            pricing_service=pricing_svc,
            damage_service=damage_svc,
            repair_service=repair_svc,
            gemini_service=gemini_svc,
        )
        if ai_only_service is None:
            ai_only_service = AiOnlyAppraisalService(
                pricing_service=pricing_svc,
                damage_service=damage_svc,
                ai_gemini_service=AiOnlyGeminiService(load_env_file=load_env_file),
            )
    else:
        appraisal_svc = appraisal_service
        if ai_only_service is None:
            ai_only_service = AiOnlyAppraisalService(
                pricing_service=appraisal_svc._pricing_service,
                damage_service=appraisal_svc._damage_service,
                ai_gemini_service=AiOnlyGeminiService(load_env_file=load_env_file),
            )

    app = FastAPI(
        title="AutoValue v2 Appraisal API",
        version="2.0.0",
        description=(
            "Three-tier vehicle valuation, CarDD defect perception, human-in-the-loop "
            "review custody, and strict Zero-Fabrication repair governance API."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_get_allowed_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    app.state.appraisal_service = appraisal_svc
    app.state.ai_only_service = ai_only_service

    @app.exception_handler(ReviewSessionNotFoundError)
    async def handle_not_found(_req: Request, exc: ReviewSessionNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(UnreviewedDetectionsPendingError)
    async def handle_pending(_req: Request, exc: UnreviewedDetectionsPendingError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(GovernanceViolationError)
    async def handle_governance(_req: Request, exc: GovernanceViolationError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(InvalidSpecificationError)
    async def handle_bad_spec(_req: Request, exc: InvalidSpecificationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(ImageValidationError)
    async def handle_bad_image(_req: Request, exc: ImageValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(InvalidReviewDecisionError)
    async def handle_bad_decision(_req: Request, exc: InvalidReviewDecisionError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(UnknownDetectionError)
    async def handle_unknown_det(_req: Request, exc: UnknownDetectionError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        svc: AppraisalService = app.state.appraisal_service
        ai_svc: AiOnlyAppraisalService = app.state.ai_only_service
        gemini_configured = bool(os.environ.get("GEMINI_API_KEY", "").strip())
        return {
            "status": "ok",
            "catboost_loaded": True,
            "catboost_model_identifier": PricingService.MODEL_IDENTIFIER,
            "catboost_sha256": EXPECTED_CATBOOST_SHA256,
            "perception_configured": svc.perception_configured,
            "cardd_model_identifier": (
                EXPECTED_CARDD_MODEL_IDENTIFIER if svc.perception_configured else None
            ),
            "cardd_expected_sha256": EXPECTED_CARDD_SHA256,
            "gemini_configured": gemini_configured,
            "gemini_model_id": ai_svc._ai_gemini_service.resolve_model_id(),
            "ai_only_demo_supported": True,
            "repair_catalog_verification_status": "UNVERIFIED_PENDING_EMPIRICAL_AUDIT",
        }

    @app.get("/api/metadata")
    def metadata() -> dict[str, Any]:
        return {
            "trained_brands": TRAINED_BRANDS,
            "trained_models": TRAINED_MODELS,
            "seller_types": ["Dealer", "Individual", "Trustmark Dealer"],
            "fuel_types": ["Diesel", "Petrol", "CNG", "LPG", "Electric"],
            "transmission_types": ["Manual", "Automatic"],
            "damage_classes": [item.value for item in CarDDDamageClass],
            "severities": [item.value for item in DefectSeverityEnum],
            "vehicle_views": [item.value for item in VehicleView],
            "feature_bounds": {
                "vehicle_age": {"min": 0, "max": 30},
                "km_driven": {"min": 100, "max": 1000000},
                "mileage": {"min": 1.0, "max": 60.0, "optional": True},
                "engine": {"min": 500.0, "max": 8000.0, "optional": True},
                "max_power": {"min": 15.0, "max": 1000.0, "optional": True},
                "seats": {"min": 2.0, "max": 14.0, "optional": True},
            },
            "presets": list(_PRESETS),
        }

    @app.get("/api/model-lab/evidence")
    def model_lab_evidence() -> dict[str, Any]:
        sample_images = (
            sorted(
                f.name
                for f in _EXAMPLES_DIR.iterdir()
                if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png"}
            )
            if _EXAMPLES_DIR.is_dir()
            else []
        )
        return {
            "datasets": {
                "cardekho": {
                    "raw_rows": 15411,
                    "cleaned_rows": 15404,
                    "modeling_rows": 15402,
                    "train_rows": 12321,
                    "test_rows": 3081,
                    "split": "80/20 random_state=42",
                    "target_transform": "y = ln(1 + selling_price), inverted via expm1()",
                    "duplicate_twin_overlap": {"count": 54, "mae_delta_inr": 41.34},
                },
                "cardd": {
                    "total_images": 4000,
                    "total_annotations": 8740,
                    "heldout_test_split": "instances_test2017.json (374 images, 785 instances)",
                    "classes": [c.value for c in CarDDDamageClass],
                },
                "dvm_car": {
                    "ads": 247236,
                    "images": 1451784,
                    "pricing_status": "EXCLUDED (UK GBP market incompatible with Indian INR baseline)",
                },
            },
            "pricing_leaderboard": [
                {"model": "CatBoost Regressor", "mae_inr": 88527.22, "rmse_inr": 164129.73, "r2": 0.9527, "status": "SELECTED_PRODUCTION"},
                {"model": "Random Forest", "mae_inr": 91173.56, "rmse_inr": 176763.02, "r2": 0.9452, "status": "BENCHMARK"},
                {"model": "XGBoost Regressor", "mae_inr": 93410.80, "rmse_inr": 181240.50, "r2": 0.9418, "status": "EXCLUDED"},
                {"model": "HistGradientBoosting", "mae_inr": 96820.14, "rmse_inr": 189510.33, "r2": 0.9362, "status": "BENCHMARK"},
                {"model": "Ridge Regression", "mae_inr": 138476.10, "rmse_inr": 238200.40, "r2": 0.9003, "status": "BASELINE"},
                {"model": "Linear Regression", "mae_inr": 141524.06, "rmse_inr": 243151.20, "r2": 0.8961, "status": "BASELINE"},
                {"model": "SVR (RBF)", "mae_inr": 158920.00, "rmse_inr": 289450.00, "r2": 0.8540, "status": "BASELINE"},
            ],
            "exp2_hybrid_exclusion": {
                "note": "Exp 2 CatBoost+XGBoost ensemble excluded: negligible MAE gain (₹88,410 vs ₹88,527) and 5 luxury outliers (>₹50L) drove 61.4% of unconstrained squared error (test RMSE ₹574,824.28).",
            },
            "yolo_validation": {
                "authentic_sha256": EXPECTED_CARDD_SHA256,
                "rejected_local_coco_sha256": "85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5",
                "val_810_metrics": {"precision": 0.737, "recall": 0.715, "map50": 0.729, "map50_95": 0.584},
                "test_374_metrics": {"precision": 0.750, "recall": 0.723, "map50": 0.750, "map50_95": 0.597},
                "colab_t4_20_image_sample": {
                    "images": 20,
                    "detections": 42,
                    "tp": 29,
                    "fp": 13,
                    "fn": 19,
                    "precision": 0.6905,
                    "recall": 0.6042,
                    "f1": 0.6444,
                    "mean_wall_clock_call_ms": 1749.28,
                    "weak_classes": {"scratch_recall": 0.2727, "crack_recall": 0.4286},
                    "scope_note": "Limited sorted 20-image sample verification; distinct from full 374-image test2017 mAP50.",
                },
                "example_images": [
                    {
                        "file_name": name,
                        "url": f"/api/model-lab/examples/{name}",
                    }
                    for name in sample_images
                ],
            },
            "repair_catalog_status": {
                "version": "2026.1_in_reference_placeholder",
                "populated_combinations": 15,
                "total_combinations": 18,
                "missing_combinations": ["glass_shatter:minor", "glass_shatter:moderate", "tire_flat:moderate"],
                "verification_status": "UNVERIFIED_PENDING_EMPIRICAL_AUDIT",
                "governance_policy": "Strict Zero-Fabrication Mode active; adjusted bounds remain None when confirmed defects exist.",
            },
            "catboost_sample_tests": _load_catboost_sample_tests(),
        }

    @app.get("/api/model-lab/examples/{file_name}")
    def get_model_lab_example(file_name: str) -> FileResponse:
        if "/" in file_name or "\\" in file_name or ".." in file_name:
            raise HTTPException(status_code=400, detail="Invalid example file name.")
        target = (_EXAMPLES_DIR / file_name).resolve()
        if not str(target).startswith(str(_EXAMPLES_DIR.resolve())) or not target.is_file():
            raise HTTPException(status_code=404, detail="Example image not found.")
        return FileResponse(target)

    @app.post("/api/appraisals/sessions", status_code=201)
    async def create_appraisal_session(
        request: Request,
        spec_json: str = Form(...),
        views_json: str = Form(default="[]"),
        conf_threshold: float = Form(default=DEFAULT_CONFIDENCE_THRESHOLD),
        actor: str = Form(default="web_appraiser"),
        images: list[UploadFile] = File(default=[]),
    ) -> dict[str, Any]:
        raw_spec, uploaded = await _parse_and_ingest_uploads(
            request=request,
            spec_json=spec_json,
            views_json=views_json,
            images=images,
        )

        svc: AppraisalService = app.state.appraisal_service
        try:
            session = await anyio.to_thread.run_sync(
                functools.partial(
                    svc.start_session,
                    spec=raw_spec,
                    uploaded_images=uploaded,
                    conf_threshold=conf_threshold,
                    actor=actor,
                )
            )
        except (
            InvalidSpecificationError,
            ImageValidationError,
            InvalidReviewDecisionError,
            GovernanceViolationError,
            UnreviewedDetectionsPendingError,
        ):
            raise
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except PricingEngineError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        state = svc.get_session_state(session.session_id)
        return _serialize_session_payload(state)

    @app.get("/api/appraisals/sessions/{session_id}")
    def get_appraisal_session(session_id: str) -> dict[str, Any]:
        svc: AppraisalService = app.state.appraisal_service
        return _serialize_session_payload(svc.get_session_state(session_id))

    @app.get("/api/appraisals/sessions/{session_id}/images/{image_id}")
    def get_session_image(session_id: str, image_id: str) -> Response:
        svc: AppraisalService = app.state.appraisal_service
        img = svc.get_uploaded_image(session_id=session_id, image_id=image_id)
        return Response(
            content=img.image_bytes,
            media_type=img.mime_type,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    @app.post("/api/appraisals/sessions/{session_id}/review")
    def submit_session_review(
        session_id: str,
        body: ReviewSubmissionRequest,
    ) -> dict[str, Any]:
        svc: AppraisalService = app.state.appraisal_service
        result: HumanReviewResult = svc.submit_review(
            session_id=session_id,
            decisions=body.decisions,
            manual_defects=body.manual_defects,
            confirm_undamaged=body.confirm_undamaged,
            reviewer_id=body.reviewer_id,
        )
        return result.model_dump(mode="json")

    @app.post("/api/appraisals/sessions/{session_id}/finalize")
    async def finalize_session_appraisal(session_id: str, request: Request) -> dict[str, Any]:
        raw_body = await request.body()
        if raw_body.strip():
            # Reject callers trying to inject client-constructed HumanReviewResult payloads
            raise HTTPException(
                status_code=422,
                detail=(
                    "Finalization accepts no request body; governance validates only "
                    "the authoritative service-held review result."
                ),
            )
        svc: AppraisalService = app.state.appraisal_service
        report: FinalAppraisalReport = svc.finalize_appraisal(session_id=session_id)
        return report.model_dump(mode="json")

    @app.post("/api/ai-demo/appraisals", status_code=201)
    async def run_ai_demo_appraisal(
        request: Request,
        spec_json: str = Form(...),
        views_json: str = Form(default="[]"),
        conf_threshold: float = Form(default=DEFAULT_CONFIDENCE_THRESHOLD),
        images: list[UploadFile] = File(default=[]),
    ) -> dict[str, Any]:
        raw_spec, uploaded = await _parse_and_ingest_uploads(
            request=request,
            spec_json=spec_json,
            views_json=views_json,
            images=images,
        )

        ai_svc: AiOnlyAppraisalService = app.state.ai_only_service
        try:
            report: AiOnlyAppraisalReport = await anyio.to_thread.run_sync(
                functools.partial(
                    ai_svc.run_appraisal,
                    spec=raw_spec,
                    uploaded_images=uploaded,
                    conf_threshold=conf_threshold,
                )
            )
        except (InvalidSpecificationError, ImageValidationError):
            raise
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except PricingEngineError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        return report.model_dump(mode="json")

    @app.get("/api/ai-demo/appraisals/{session_id}")
    def get_ai_demo_appraisal(session_id: str) -> dict[str, Any]:
        ai_svc: AiOnlyAppraisalService = app.state.ai_only_service
        return ai_svc.get_report(session_id).model_dump(mode="json")

    @app.get("/api/ai-demo/appraisals/{session_id}/images/{image_id}")
    def get_ai_demo_image(session_id: str, image_id: str) -> Response:
        ai_svc: AiOnlyAppraisalService = app.state.ai_only_service
        img = ai_svc.get_uploaded_image(session_id=session_id, image_id=image_id)
        return Response(
            content=img.image_bytes,
            media_type=img.mime_type,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    return app


app = create_app()
