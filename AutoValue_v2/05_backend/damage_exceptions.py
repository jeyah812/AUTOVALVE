"""Errors raised by the damage perception components."""


class DamagePerceptionError(Exception):
    """Base exception for damage perception failures."""


class ImageValidationError(DamagePerceptionError):
    """Raised when an uploaded image is unsupported or unreadable."""


class CheckpointNotFoundError(DamagePerceptionError):
    """Raised when the configured CarDD checkpoint does not exist."""


class CheckpointIntegrityError(DamagePerceptionError):
    """Raised when a checkpoint does not match the pinned CarDD hash."""


class TaxonomyMismatchError(DamagePerceptionError):
    """Raised when model class names differ from the CarDD taxonomy."""


class InferenceBackendError(DamagePerceptionError):
    """Raised when an inference backend cannot load or run the model."""


class DetectionInferenceError(DamagePerceptionError):
    """Raised when inference fails or returns invalid metadata."""
