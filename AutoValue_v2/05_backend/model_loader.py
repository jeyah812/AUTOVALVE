"""
AutoValue v2 - Model Artifact Loader & Cryptographic Verification Utility
File: AutoValue_v2/05_backend/model_loader.py
"""

from __future__ import annotations
import os
import hashlib
from typing import Optional, Any
import joblib

try:
    from .exceptions import (
        ModelNotFoundError,
        ModelIntegrityError,
        ModelLoadError,
    )
    from .schemas import CATBOOST_PIPELINE_FEATURE_ORDER
except (ImportError, ValueError):
    from exceptions import (
        ModelNotFoundError,
        ModelIntegrityError,
        ModelLoadError,
    )
    from schemas import CATBOOST_PIPELINE_FEATURE_ORDER


# Pinned Cryptographic Checkpoint Fingerprints
EXPECTED_CATBOOST_SHA256 = "0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f"
DEFAULT_CATBOOST_MODEL_PATH = "models/catboost_price_model.pkl"

# In-memory pipeline cache
_CACHED_MODEL: Optional[Any] = None
_CACHED_MODEL_PATH: Optional[str] = None


def compute_file_sha256(file_path: str, chunk_size: int = 65536) -> str:
    """
    Computes the SHA-256 cryptographic hash of a file on disk using streaming chunks.
    """
    if not os.path.isfile(file_path):
        raise ModelNotFoundError(f"Target model file not found at: '{file_path}'")

    hasher = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(chunk_size), b""):
                hasher.update(chunk)
    except Exception as e:
        raise ModelLoadError(f"Failed to read model artifact at '{file_path}': {e}") from e

    return hasher.hexdigest()


def verify_model_hash(file_path: str, expected_hash: str = EXPECTED_CATBOOST_SHA256) -> bool:
    """
    Verifies that the file at file_path exactly matches the expected SHA-256 hash.
    Raises ModelIntegrityError if the hash mismatches.
    """
    actual_hash = compute_file_sha256(file_path)
    if actual_hash.lower() != expected_hash.lower():
        raise ModelIntegrityError(
            f"Cryptographic verification failed for model at '{file_path}'. "
            f"Expected SHA-256: {expected_hash}, got: {actual_hash}. "
            "Refusing to load untrusted or corrupted checkpoint."
        )
    return True


def load_catboost_model(
    model_path: Optional[str] = None,
    verify_hash: bool = True,
    force_reload: bool = False
) -> Any:
    """
    Loads and validates the authentic CatBoost pricing pipeline artifact using joblib.

    Args:
        model_path: Filesystem path to the .pkl artifact. Defaults to DEFAULT_CATBOOST_MODEL_PATH.
        verify_hash: Whether to verify the SHA-256 fingerprint before loading.
        force_reload: Whether to bypass in-memory caching and re-read from disk.

    Returns:
        The deserialized scikit-learn Pipeline instance containing the preprocessor and CatBoostRegressor.

    Raises:
        ModelNotFoundError: If the file does not exist on disk.
        ModelIntegrityError: If the SHA-256 hash does not match EXPECTED_CATBOOST_SHA256.
        ModelLoadError: If deserialization fails or the pipeline structure is invalid.
    """
    global _CACHED_MODEL, _CACHED_MODEL_PATH

    target_path = model_path or DEFAULT_CATBOOST_MODEL_PATH

    # Normalize path
    target_path = os.path.abspath(target_path)

    if not os.path.exists(target_path):
        raise ModelNotFoundError(
            f"CatBoost model artifact not found at: '{target_path}'. "
            "Please ensure 'models/catboost_price_model.pkl' is present in the workspace."
        )

    # Return cached instance if already loaded from the same path
    if not force_reload and _CACHED_MODEL is not None and _CACHED_MODEL_PATH == target_path:
        return _CACHED_MODEL

    # Verify SHA-256 hash before reading/unpickling
    if verify_hash:
        verify_model_hash(target_path, EXPECTED_CATBOOST_SHA256)

    # Deserialize artifact using joblib
    try:
        loaded_pipeline = joblib.load(target_path)
    except Exception as e:
        raise ModelLoadError(
            f"Failed to deserialize CatBoost model artifact at '{target_path}': {e}"
        ) from e

    # Structural sanity checks
    if not hasattr(loaded_pipeline, "predict"):
        raise ModelLoadError(
            f"Loaded artifact of type {type(loaded_pipeline)} does not implement 'predict'."
        )

    # Validate feature names and ordering if available on the pipeline
    if hasattr(loaded_pipeline, "feature_names_in_"):
        actual_features = list(loaded_pipeline.feature_names_in_)
        if actual_features != CATBOOST_PIPELINE_FEATURE_ORDER:
            raise ModelLoadError(
                f"Model feature order mismatch. Expected: {CATBOOST_PIPELINE_FEATURE_ORDER}, "
                f"got: {actual_features}"
            )

    # Update cache
    _CACHED_MODEL = loaded_pipeline
    _CACHED_MODEL_PATH = target_path

    return _CACHED_MODEL


def clear_model_cache() -> None:
    """Clears the in-memory cached model instance."""
    global _CACHED_MODEL, _CACHED_MODEL_PATH
    _CACHED_MODEL = None
    _CACHED_MODEL_PATH = None
