"""Focused tests for image validation and governed damage perception."""

from __future__ import annotations

import hashlib
from io import BytesIO

import pytest
from PIL import Image
from pydantic import ValidationError

from damage_exceptions import (
    CheckpointIntegrityError,
    CheckpointNotFoundError,
    DetectionInferenceError,
    InferenceBackendError,
    ImageValidationError,
    TaxonomyMismatchError,
)
from damage_schemas import (
    CarDDDamageClass,
    DetectionReviewStatus,
    DetectionRunStatus,
    ImageInferenceResult,
    InferencePrediction,
    UploadedImage,
    VehicleView,
)
from damage_service import DamageDetectionService
from image_validation import validate_uploaded_image
from yolo_inference_adapter import (
    EXPECTED_CARDD_CLASSES,
    EXPECTED_CARDD_MODEL_IDENTIFIER,
    InferenceConfig,
    UltralyticsYoloAdapter,
    compute_checkpoint_sha256,
    validate_cardd_class_names,
    verify_checkpoint_sha256,
)


def _image_bytes(image_format: str = "PNG") -> bytes:
    image = Image.new("RGB", (20, 12), color=(25, 50, 75))
    output = BytesIO()
    image.save(output, format=image_format)
    return output.getvalue()


class FakeInferenceAdapter:
    model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER
    class_names = EXPECTED_CARDD_CLASSES

    def __init__(self, predictions=None, failure=None):
        self.predictions = predictions or []
        self.failure = failure
        self.calls = []

    def predict(self, image, confidence_threshold, config):
        self.calls.append((image, confidence_threshold, config))
        if self.failure:
            raise self.failure
        return ImageInferenceResult(
            image_id=image.image_id,
            model_identifier=self.model_identifier,
            inference_time_ms=4.5,
            predictions=self.predictions,
        )


def _upload(file_name: str, view: VehicleView) -> UploadedImage:
    return validate_uploaded_image(
        _image_bytes(),
        file_name,
        vehicle_view=view,
        mime_type="image/png",
        original_reference=f"upload://vehicle/{file_name}",
    )


def test_valid_image_ingestion_preserves_reference_bytes_and_view():
    original = _image_bytes()
    uploaded = validate_uploaded_image(
        original,
        "front.png",
        vehicle_view="front",
        mime_type="image/png",
        original_reference="upload://appraisal/front.png",
    )

    assert uploaded.width == 20
    assert uploaded.height == 12
    assert uploaded.vehicle_view is VehicleView.FRONT
    assert uploaded.original_reference == "upload://appraisal/front.png"
    assert uploaded.image_bytes == original
    assert uploaded.sha256_hash == hashlib.sha256(original).hexdigest()


@pytest.mark.parametrize(
    ("data", "file_name", "mime_type"),
    [
        (b"not an image", "photo.png", "image/png"),
        (_image_bytes(), "photo.gif", "image/gif"),
        (_image_bytes(), "photo.png", "image/jpeg"),
    ],
)
def test_invalid_or_corrupted_images_are_rejected(data, file_name, mime_type):
    with pytest.raises(ImageValidationError):
        validate_uploaded_image(data, file_name, mime_type=mime_type)


def test_oversized_image_is_rejected():
    with pytest.raises(ImageValidationError, match="maximum allowed"):
        validate_uploaded_image(b"x" * 11, "large.png", max_bytes=10)


def test_checkpoint_hash_verification_and_missing_checkpoint(tmp_path):
    checkpoint = tmp_path / "checkpoint.pt"
    checkpoint.write_bytes(b"fixture checkpoint bytes")
    expected = hashlib.sha256(checkpoint.read_bytes()).hexdigest()

    assert compute_checkpoint_sha256(checkpoint) == expected
    assert verify_checkpoint_sha256(checkpoint, expected) is True
    with pytest.raises(CheckpointIntegrityError, match="SHA-256 mismatch"):
        verify_checkpoint_sha256(checkpoint, "0" * 64)
    with pytest.raises(CheckpointNotFoundError):
        compute_checkpoint_sha256(tmp_path / "missing.pt")


def test_non_authentic_checkpoint_is_rejected_before_model_loading(tmp_path):
    checkpoint = tmp_path / "best.pt"
    checkpoint.write_bytes(b"generic or corrupt checkpoint")

    with pytest.raises(CheckpointIntegrityError, match="SHA-256 mismatch"):
        UltralyticsYoloAdapter(checkpoint)


def test_adapter_stores_actual_checkpoint_sha256_string_after_verification(
    tmp_path, monkeypatch
):
    import sys
    import types
    import yolo_inference_adapter

    checkpoint = tmp_path / "best.pt"
    checkpoint.write_bytes(b"pinned cardd checkpoint payload")
    expected_hash = hashlib.sha256(checkpoint.read_bytes()).hexdigest()

    class FakeYoloModel:
        def __init__(self, path):
            self.path = path
            self.names = dict(EXPECTED_CARDD_CLASSES)

    fake_ultralytics = types.SimpleNamespace(YOLO=FakeYoloModel)
    monkeypatch.setitem(sys.modules, "ultralytics", fake_ultralytics)
    monkeypatch.setattr(yolo_inference_adapter, "EXPECTED_CARDD_SHA256", expected_hash)

    adapter = UltralyticsYoloAdapter(checkpoint)

    assert isinstance(adapter.checkpoint_sha256, str)
    assert not isinstance(adapter.checkpoint_sha256, bool)
    assert adapter.checkpoint_sha256 == expected_hash
    assert len(adapter.checkpoint_sha256) == 64

    # Tampering the checkpoint after pinning must still raise CheckpointIntegrityError
    checkpoint.write_bytes(b"tampered cardd checkpoint payload")
    with pytest.raises(CheckpointIntegrityError, match="SHA-256 mismatch"):
        UltralyticsYoloAdapter(checkpoint)


def test_six_class_taxonomy_requires_exact_index_to_name_mapping():
    assert validate_cardd_class_names(EXPECTED_CARDD_CLASSES) == EXPECTED_CARDD_CLASSES
    assert validate_cardd_class_names(list(EXPECTED_CARDD_CLASSES.values())) == (
        EXPECTED_CARDD_CLASSES
    )
    with pytest.raises(TaxonomyMismatchError):
        validate_cardd_class_names({**EXPECTED_CARDD_CLASSES, 6: "car"})
    with pytest.raises(TaxonomyMismatchError):
        validate_cardd_class_names({**EXPECTED_CARDD_CLASSES, 0: "person"})


def test_service_rejects_an_unpinned_backend_or_wrong_class_mapping():
    unpinned_adapter = FakeInferenceAdapter()
    unpinned_adapter.model_identifier = "generic-yolo:sha256:unknown"
    with pytest.raises(InferenceBackendError, match="not pinned"):
        DamageDetectionService(unpinned_adapter)

    wrong_taxonomy_adapter = FakeInferenceAdapter()
    wrong_taxonomy_adapter.class_names = {0: "person"}
    with pytest.raises(TaxonomyMismatchError):
        DamageDetectionService(wrong_taxonomy_adapter)


@pytest.mark.parametrize(
    "bbox",
    [
        [0.6, 0.2, 0.4, 0.8],
        [-0.1, 0.2, 0.4, 0.8],
        [0.1, 0.2, 1.1, 0.8],
        [0.1, 0.2, 0.4],
    ],
)
def test_invalid_bounding_boxes_are_rejected(bbox):
    with pytest.raises(ValueError):
        InferencePrediction(class_id=0, confidence=0.8, bbox_xyxy=bbox)


def test_multiple_views_keep_distinct_records_and_require_human_review():
    adapter = FakeInferenceAdapter(
        predictions=[
            {
                "class_id": 1,
                "confidence": 0.82,
                "bbox_xyxy": [0.1, 0.2, 0.6, 0.8],
            }
        ]
    )
    service = DamageDetectionService(adapter)
    images = [
        _upload("front.png", VehicleView.FRONT),
        _upload("left.png", VehicleView.SIDE_LEFT),
    ]

    result = service.detect_defects(images)

    assert result.status is DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED
    assert len(result.detections) == 2
    assert result.detections[0].detection_id != result.detections[1].detection_id
    assert [item.vehicle_view for item in result.detections] == [
        VehicleView.FRONT,
        VehicleView.SIDE_LEFT,
    ]
    assert all(item.damage_class is CarDDDamageClass.SCRATCH for item in result.detections)
    assert all(
        item.review_status is DetectionReviewStatus.PENDING_REVIEW
        for item in result.detections
    )
    assert all(item.model_identifier == adapter.model_identifier for item in result.detections)
    assert [summary.inference_time_ms for summary in result.image_results] == [4.5, 4.5]
    assert all(item.image_reference.startswith("upload://") for item in result.detections)
    with pytest.raises(ValidationError):
        result.detections[0].review_status = "APPROVED"
    assert isinstance(result.detections[0].bbox_xyxy, tuple)


def test_zero_detections_are_logged_without_claiming_undamaged():
    result = DamageDetectionService(FakeInferenceAdapter()).detect_defects(
        [_upload("front.png", VehicleView.FRONT)]
    )

    assert result.status is DetectionRunStatus.ZERO_DETECTIONS_LOGGED
    assert result.detections == ()
    assert result.image_results[0].detection_count == 0
    assert "do not establish" in result.interpretation_note


def test_empty_input_is_distinct_from_zero_detections():
    result = DamageDetectionService(FakeInferenceAdapter()).detect_defects([])

    assert result.status is DetectionRunStatus.NO_IMAGES_PROVIDED
    assert result.image_results == ()


def test_confidence_threshold_and_phase_five_config_are_applied():
    adapter = FakeInferenceAdapter(
        predictions=[
            {
                "class_id": 0,
                "confidence": 0.4,
                "bbox_xyxy": [0.1, 0.1, 0.3, 0.4],
            }
        ]
    )
    service = DamageDetectionService(adapter)

    result = service.detect_defects(
        [_upload("front.png", VehicleView.FRONT)],
        conf_threshold=0.5,
    )

    assert result.detections == ()
    _, threshold, config = adapter.calls[0]
    assert threshold == 0.5
    assert config == InferenceConfig(iou_threshold=0.45, image_size=640)


def test_inference_failure_is_reported_with_image_context():
    service = DamageDetectionService(
        FakeInferenceAdapter(failure=RuntimeError("backend unavailable"))
    )
    image = _upload("front.png", VehicleView.FRONT)

    with pytest.raises(DetectionInferenceError, match=image.image_id):
        service.detect_defects([image])


def test_invalid_confidence_threshold_is_rejected():
    service = DamageDetectionService(FakeInferenceAdapter())
    with pytest.raises(ValueError, match="between 0.25 and 1.0"):
        service.detect_defects([], conf_threshold=0.1)
