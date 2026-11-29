"""
AutoValue v2 - Model Loader & Integrity Unit Tests
File: AutoValue_v2/05_backend/tests/test_model_loader.py
"""

from __future__ import annotations
import os
import pytest
from exceptions import (
    ModelNotFoundError,
    ModelIntegrityError,
    ModelLoadError,
)
from model_loader import (
    load_catboost_model,
    verify_model_hash,
    compute_file_sha256,
    clear_model_cache,
    DEFAULT_CATBOOST_MODEL_PATH,
    EXPECTED_CATBOOST_SHA256,
)
from schemas import CATBOOST_PIPELINE_FEATURE_ORDER


class TestModelLoader:
    """Tests model artifact verification, cryptographic hashing, and pipeline loading."""

    def test_artifact_exists_and_size_valid(self):
        """Authentic CatBoost artifact exists and has expected size (> 2.5 MB)."""
        assert os.path.exists(DEFAULT_CATBOOST_MODEL_PATH)
        file_size = os.path.getsize(DEFAULT_CATBOOST_MODEL_PATH)
        assert file_size == 2_947_865, f"Unexpected artifact size: {file_size}"

    def test_authentic_sha256_hash_matches(self):
        """Calculated SHA-256 matches authentic fingerprint exactly."""
        calculated = compute_file_sha256(DEFAULT_CATBOOST_MODEL_PATH)
        assert calculated == EXPECTED_CATBOOST_SHA256

    def test_verify_model_hash_success(self):
        """verify_model_hash returns True when hash matches."""
        assert verify_model_hash(DEFAULT_CATBOOST_MODEL_PATH, EXPECTED_CATBOOST_SHA256) is True

    def test_verify_model_hash_mismatch_raises_integrity_error(self):
        """verify_model_hash raises ModelIntegrityError on incorrect hash."""
        bogus_hash = "0000000000000000000000000000000000000000000000000000000000000000"
        with pytest.raises(ModelIntegrityError) as exc_info:
            verify_model_hash(DEFAULT_CATBOOST_MODEL_PATH, bogus_hash)
        assert "Cryptographic verification failed" in str(exc_info.value)

    def test_load_catboost_model_success(self):
        """load_catboost_model loads pipeline with verify_hash=True."""
        pipeline = load_catboost_model(DEFAULT_CATBOOST_MODEL_PATH, verify_hash=True)
        assert hasattr(pipeline, "predict")
        assert hasattr(pipeline, "feature_names_in_")
        assert list(pipeline.feature_names_in_) == CATBOOST_PIPELINE_FEATURE_ORDER

    def test_missing_model_file_raises_model_not_found_error(self, tmp_path):
        """Non-existent path raises ModelNotFoundError."""
        non_existent = str(tmp_path / "does_not_exist_model.pkl")
        with pytest.raises(ModelNotFoundError) as exc_info:
            load_catboost_model(non_existent, verify_hash=True)
        assert "not found" in str(exc_info.value)

    def test_corrupted_model_file_raises_model_load_error(self, tmp_path):
        """A corrupted or 0-byte file raises ModelLoadError when hash check is bypassed."""
        corrupt_file = tmp_path / "corrupt_model.pkl"
        corrupt_file.write_bytes(b"not a valid joblib or pickle artifact content")
        with pytest.raises(ModelLoadError) as exc_info:
            load_catboost_model(str(corrupt_file), verify_hash=False)
        assert "failed to deserialize" in str(exc_info.value).lower()

    def test_model_cache_behavior(self):
        """load_catboost_model returns cached instance when force_reload=False."""
        clear_model_cache()
        model_1 = load_catboost_model(DEFAULT_CATBOOST_MODEL_PATH, verify_hash=True, force_reload=False)
        model_2 = load_catboost_model(DEFAULT_CATBOOST_MODEL_PATH, verify_hash=True, force_reload=False)
        assert model_1 is model_2

        # When force_reload=True, returns fresh reload
        model_3 = load_catboost_model(DEFAULT_CATBOOST_MODEL_PATH, verify_hash=True, force_reload=True)
        assert model_3 is not model_1
