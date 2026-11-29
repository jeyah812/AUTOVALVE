"""
AutoValue v2 - Backend Module
Package: AutoValue_v2.05_backend
"""

try:
    from .schemas import (
        VehicleSpecification,
        PricingResponse,
        CATBOOST_PIPELINE_FEATURE_ORDER,
    )
    from .exceptions import (
        PricingEngineError,
        ModelNotFoundError,
        ModelIntegrityError,
        ModelLoadError,
        InvalidSpecificationError,
        PredictionError,
        InvalidPredictionOutputError,
    )
    from .model_loader import (
        load_catboost_model,
        verify_model_hash,
        compute_file_sha256,
        clear_model_cache,
        EXPECTED_CATBOOST_SHA256,
        DEFAULT_CATBOOST_MODEL_PATH,
    )
    from .pricing_service import PricingService
except (ImportError, ValueError):
    from schemas import (
        VehicleSpecification,
        PricingResponse,
        CATBOOST_PIPELINE_FEATURE_ORDER,
    )
    from exceptions import (
        PricingEngineError,
        ModelNotFoundError,
        ModelIntegrityError,
        ModelLoadError,
        InvalidSpecificationError,
        PredictionError,
        InvalidPredictionOutputError,
    )
    from model_loader import (
        load_catboost_model,
        verify_model_hash,
        compute_file_sha256,
        clear_model_cache,
        EXPECTED_CATBOOST_SHA256,
        DEFAULT_CATBOOST_MODEL_PATH,
    )
    from pricing_service import PricingService

__all__ = [
    "VehicleSpecification",
    "PricingResponse",
    "CATBOOST_PIPELINE_FEATURE_ORDER",
    "PricingEngineError",
    "ModelNotFoundError",
    "ModelIntegrityError",
    "ModelLoadError",
    "InvalidSpecificationError",
    "PredictionError",
    "InvalidPredictionOutputError",
    "load_catboost_model",
    "verify_model_hash",
    "compute_file_sha256",
    "clear_model_cache",
    "EXPECTED_CATBOOST_SHA256",
    "DEFAULT_CATBOOST_MODEL_PATH",
    "PricingService",
]
