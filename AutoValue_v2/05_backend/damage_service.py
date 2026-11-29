"""Governed damage candidate generation with human review as the only disposition."""

from __future__ import annotations

from collections.abc import Sequence

try:
    from .damage_exceptions import DetectionInferenceError, InferenceBackendError
    from .damage_schemas import (
        EXPECTED_CARDD_CLASSES,
        CarDDDamageClass,
        DamageDetection,
        DamageDetectionBatch,
        DetectionRunStatus,
        ImageInferenceSummary,
        UploadedImage,
    )
    from .yolo_inference_adapter import (
        DamageInferenceAdapter,
        EXPECTED_CARDD_MODEL_IDENTIFIER,
        InferenceConfig,
        validate_cardd_class_names,
    )
except ImportError:
    from damage_exceptions import DetectionInferenceError, InferenceBackendError
    from damage_schemas import (
        EXPECTED_CARDD_CLASSES,
        CarDDDamageClass,
        DamageDetection,
        DamageDetectionBatch,
        DetectionRunStatus,
        ImageInferenceSummary,
        UploadedImage,
    )
    from yolo_inference_adapter import (
        DamageInferenceAdapter,
        EXPECTED_CARDD_MODEL_IDENTIFIER,
        InferenceConfig,
        validate_cardd_class_names,
    )


DEFAULT_CONFIDENCE_THRESHOLD = 0.25
_INTERPRETATION_NOTE = (
    "Detections are unreviewed candidates. Zero detections do not establish "
    "that a vehicle is undamaged."
)


class DamageDetectionService:
    """Runs perception through an injected backend and never assigns review decisions."""

    def __init__(
        self,
        inference_adapter: DamageInferenceAdapter,
        config: InferenceConfig | None = None,
    ) -> None:
        if inference_adapter.model_identifier != EXPECTED_CARDD_MODEL_IDENTIFIER:
            raise InferenceBackendError(
                "Inference adapter is not pinned to the authentic CarDD checkpoint "
                f"({EXPECTED_CARDD_MODEL_IDENTIFIER})."
            )
        try:
            validate_cardd_class_names(inference_adapter.class_names)
        except AttributeError as exc:
            raise InferenceBackendError(
                "Inference adapter must expose class_names for strict CarDD taxonomy validation."
            ) from exc
        self._inference_adapter = inference_adapter
        self._config = config or InferenceConfig()

    def detect_defects(
        self,
        images: Sequence[UploadedImage],
        conf_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    ) -> DamageDetectionBatch:
        if not DEFAULT_CONFIDENCE_THRESHOLD <= conf_threshold <= 1.0:
            raise ValueError("Confidence threshold must be between 0.25 and 1.0.")
        if not images:
            return DamageDetectionBatch(
                status=DetectionRunStatus.NO_IMAGES_PROVIDED,
                interpretation_note=_INTERPRETATION_NOTE,
            )

        detections: list[DamageDetection] = []
        image_results: list[ImageInferenceSummary] = []
        for image in images:
            try:
                result = self._inference_adapter.predict(
                    image=image,
                    confidence_threshold=conf_threshold,
                    config=self._config,
                )
            except Exception as exc:
                raise DetectionInferenceError(
                    f"Inference failed for image '{image.image_id}' "
                    f"({image.original_reference}): {exc}"
                ) from exc

            if result.image_id != image.image_id:
                raise DetectionInferenceError(
                    f"Inference backend returned image ID '{result.image_id}' "
                    f"for input image '{image.image_id}'."
                )
            if result.model_identifier != EXPECTED_CARDD_MODEL_IDENTIFIER:
                raise DetectionInferenceError(
                    "Inference backend returned a model identifier that is not "
                    "the SHA-256-pinned CarDD checkpoint."
                )

            image_detections: list[DamageDetection] = []
            for prediction in result.predictions:
                if prediction.confidence < conf_threshold:
                    continue
                try:
                    damage_class = CarDDDamageClass(
                        EXPECTED_CARDD_CLASSES[prediction.class_id]
                    )
                except (KeyError, ValueError) as exc:
                    raise DetectionInferenceError(
                        f"Inference backend returned unknown CarDD class ID "
                        f"{prediction.class_id}."
                    ) from exc
                image_detections.append(
                    DamageDetection(
                        image_id=image.image_id,
                        image_reference=image.original_reference,
                        vehicle_view=image.vehicle_view,
                        damage_class=damage_class,
                        confidence=prediction.confidence,
                        bbox_xyxy=prediction.bbox_xyxy,
                        model_identifier=result.model_identifier,
                    )
                )

            detections.extend(image_detections)
            image_results.append(
                ImageInferenceSummary(
                    image_id=image.image_id,
                    image_reference=image.original_reference,
                    vehicle_view=image.vehicle_view,
                    model_identifier=result.model_identifier,
                    inference_time_ms=result.inference_time_ms,
                    detection_count=len(image_detections),
                )
            )

        return DamageDetectionBatch(
            status=(
                DetectionRunStatus.CANDIDATE_DEFECTS_DETECTED
                if detections
                else DetectionRunStatus.ZERO_DETECTIONS_LOGGED
            ),
            image_results=image_results,
            detections=detections,
            interpretation_note=_INTERPRETATION_NOTE,
        )
