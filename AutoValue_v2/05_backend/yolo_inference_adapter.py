"""Strictly pinned Ultralytics adapter for the authentic CarDD YOLO11s model."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Protocol

from PIL import Image, ImageOps

try:
    from .damage_exceptions import (
        CheckpointIntegrityError,
        CheckpointNotFoundError,
        InferenceBackendError,
        TaxonomyMismatchError,
    )
    from .damage_schemas import (
        EXPECTED_CARDD_CLASSES,
        ImageInferenceResult,
        UploadedImage,
    )
except ImportError:
    from damage_exceptions import (
        CheckpointIntegrityError,
        CheckpointNotFoundError,
        InferenceBackendError,
        TaxonomyMismatchError,
    )
    from damage_schemas import (
        EXPECTED_CARDD_CLASSES,
        ImageInferenceResult,
        UploadedImage,
    )


EXPECTED_CARDD_SHA256 = (
    "dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca"
)
EXPECTED_CARDD_MODEL_IDENTIFIER = f"cardd-yolo11s:sha256:{EXPECTED_CARDD_SHA256}"
DEFAULT_IOU_THRESHOLD = 0.45
DEFAULT_IMAGE_SIZE = 640


@dataclass(frozen=True)
class InferenceConfig:
    iou_threshold: float = DEFAULT_IOU_THRESHOLD
    image_size: int = DEFAULT_IMAGE_SIZE

    def __post_init__(self) -> None:
        if not 0.0 < self.iou_threshold <= 1.0:
            raise ValueError("IoU threshold must be greater than 0 and at most 1.")
        if self.image_size <= 0:
            raise ValueError("Image size must be a positive integer.")


class DamageInferenceAdapter(Protocol):
    """Interface implemented by local or explicitly configured remote backends."""

    @property
    def model_identifier(self) -> str:
        """SHA-256-pinned model identity used for provenance."""
        ...

    @property
    def class_names(self) -> Mapping[int, str]:
        """Exact index-to-name mapping exposed by the loaded model."""
        ...

    def predict(
        self,
        image: UploadedImage,
        confidence_threshold: float,
        config: InferenceConfig,
    ) -> ImageInferenceResult:
        """Return normalized candidate detections for one image."""


def compute_checkpoint_sha256(checkpoint_path: str | Path) -> str:
    path = Path(checkpoint_path)
    if not path.is_file():
        raise CheckpointNotFoundError(f"CarDD checkpoint not found at '{path}'.")

    digest = hashlib.sha256()
    try:
        with path.open("rb") as checkpoint:
            for chunk in iter(lambda: checkpoint.read(65536), b""):
                digest.update(chunk)
    except OSError as exc:
        raise CheckpointIntegrityError(
            f"Could not read CarDD checkpoint at '{path}': {exc}"
        ) from exc
    return digest.hexdigest()


def verify_checkpoint_sha256(
    checkpoint_path: str | Path,
    expected_sha256: str = EXPECTED_CARDD_SHA256,
) -> bool:
    actual_sha256 = compute_checkpoint_sha256(checkpoint_path)
    if actual_sha256.lower() != expected_sha256.lower():
        raise CheckpointIntegrityError(
            "CarDD checkpoint SHA-256 mismatch; refusing to load weights. "
            f"Expected {expected_sha256}, got {actual_sha256}."
        )
    return True


def validate_cardd_class_names(
    class_names: Mapping[int, str] | Sequence[str],
) -> Mapping[int, str]:
    if isinstance(class_names, Mapping):
        names = dict(class_names)
    else:
        names = dict(enumerate(class_names))

    if names != EXPECTED_CARDD_CLASSES:
        raise TaxonomyMismatchError(
            "YOLO class taxonomy mismatch. "
            f"Expected {EXPECTED_CARDD_CLASSES}, got {names}."
        )
    return MappingProxyType(names)


class UltralyticsYoloAdapter:
    """Loads only the SHA-256-pinned CarDD checkpoint; CPU is the default device."""

    def __init__(
        self,
        checkpoint_path: str | Path,
        device: str = "cpu",
        config: InferenceConfig | None = None,
    ) -> None:
        self.checkpoint_path = Path(checkpoint_path)
        self.device = device
        self.config = config or InferenceConfig()
        verify_checkpoint_sha256(
            self.checkpoint_path,
            expected_sha256=EXPECTED_CARDD_SHA256,
        )
        self.checkpoint_sha256 = compute_checkpoint_sha256(self.checkpoint_path)
        self.model_identifier = EXPECTED_CARDD_MODEL_IDENTIFIER

        self._validate_device()
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise InferenceBackendError(
                "Ultralytics is required to load the CarDD YOLO11s checkpoint."
            ) from exc

        try:
            self._model = YOLO(str(self.checkpoint_path))
        except Exception as exc:
            raise InferenceBackendError(
                f"Failed to load verified CarDD checkpoint: {exc}"
            ) from exc
        self.class_names = validate_cardd_class_names(self._model.names)

    def _validate_device(self) -> None:
        if self.device == "cpu":
            return
        if self.device != "cuda" and not (
            self.device.startswith("cuda:")
            and self.device[5:].isdigit()
        ):
            raise InferenceBackendError(
                "Device must be 'cpu' or an explicit CUDA device such as 'cuda:0'."
            )
        try:
            import torch
        except ImportError as exc:
            raise InferenceBackendError(
                "PyTorch is required when a CUDA device is explicitly selected."
            ) from exc
        if not torch.cuda.is_available():
            raise InferenceBackendError(
                f"CUDA device '{self.device}' was requested, but CUDA is unavailable."
            )

    def predict(
        self,
        image: UploadedImage,
        confidence_threshold: float,
        config: InferenceConfig,
    ) -> ImageInferenceResult:
        try:
            from io import BytesIO

            with Image.open(BytesIO(image.image_bytes)) as source_image:
                inference_image = ImageOps.exif_transpose(source_image).convert("RGB")

            started_at = time.perf_counter()
            results = self._model.predict(
                source=inference_image,
                imgsz=config.image_size,
                conf=confidence_threshold,
                iou=config.iou_threshold,
                device=self.device,
                verbose=False,
            )
            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            if len(results) != 1:
                raise InferenceBackendError(
                    f"Expected one YOLO result for image '{image.image_id}', got {len(results)}."
                )

            predictions = []
            boxes = results[0].boxes
            if boxes is not None:
                for box in boxes:
                    predictions.append(
                        {
                            "class_id": int(box.cls[0].item()),
                            "confidence": float(box.conf[0].item()),
                            "bbox_xyxy": [
                                float(coordinate)
                                for coordinate in box.xyxyn[0].tolist()
                            ],
                        }
                    )

            return ImageInferenceResult(
                image_id=image.image_id,
                model_identifier=self.model_identifier,
                inference_time_ms=elapsed_ms,
                predictions=predictions,
            )
        except InferenceBackendError:
            raise
        except Exception as exc:
            raise InferenceBackendError(
                f"CarDD inference failed for image '{image.image_id}': {exc}"
            ) from exc
