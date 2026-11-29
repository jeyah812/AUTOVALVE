"""
AutoValue v2 - Backend Exception Hierarchy
File: AutoValue_v2/05_backend/exceptions.py
"""

class PricingEngineError(Exception):
    """Base exception for all errors originating from the pricing engine."""
    pass


class ModelNotFoundError(PricingEngineError):
    """Raised when the CatBoost model artifact cannot be found at the specified path."""
    pass


class ModelIntegrityError(PricingEngineError):
    """Raised when the model artifact fails SHA-256 cryptographic hash verification."""
    pass


class ModelLoadError(PricingEngineError):
    """Raised when deserializing or unpickling the model artifact fails."""
    pass


class InvalidSpecificationError(PricingEngineError):
    """Raised when vehicle specifications fail schema validation or contain out-of-domain values."""
    pass


class PredictionError(PricingEngineError):
    """Raised when the model pipeline fails during inference execution."""
    pass


class InvalidPredictionOutputError(PricingEngineError):
    """Raised when the model returns unexpected, non-finite, or non-positive price values."""
    pass
