"""
AutoValue v2 - PricingService Functional & Error Handling Unit Tests
File: AutoValue_v2/05_backend/tests/test_pricing_service.py
"""

from __future__ import annotations
import pytest
import numpy as np
from unittest.mock import MagicMock

from pricing_service import PricingService
from schemas import VehicleSpecification, PricingResponse
from exceptions import (
    InvalidSpecificationError,
    PredictionError,
    InvalidPredictionOutputError,
)


class TestPricingServicePrediction:
    """Tests core prediction functionality of PricingService."""

    def test_single_prediction_complete_spec(self, pricing_service: PricingService, sample_complete_spec):
        """Single prediction with complete specification returns valid PricingResponse."""
        response = pricing_service.predict_base_price(sample_complete_spec)
        assert isinstance(response, PricingResponse)
        assert response.predicted_base_price > 0
        assert response.currency == "INR"
        assert response.prediction_status == "SUCCESS"
        assert response.model_identifier == pricing_service.MODEL_IDENTIFIER
        assert response.inference_time_ms >= 0.0
        assert response.log_prediction > 0
        assert response.is_out_of_vocabulary is False
        assert response.out_of_vocabulary_warning is None
        assert response.features_used["brand"] == "Maruti"
        assert response.features_used["mileage"] == 21.21

    def test_single_prediction_minimal_spec(self, pricing_service: PricingService, sample_minimal_spec):
        """Single prediction with omitted optional specs succeeds via median imputation."""
        response = pricing_service.predict_base_price(sample_minimal_spec)
        assert isinstance(response, PricingResponse)
        assert response.predicted_base_price > 0
        assert response.features_used["mileage"] is None
        assert response.features_used["engine"] is None
        assert response.features_used["max_power"] is None
        assert response.features_used["seats"] is None

    def test_single_prediction_raw_dict_input(self, pricing_service: PricingService, sample_complete_spec_dict):
        """Passing raw dictionary validates and produces valid PricingResponse."""
        response = pricing_service.predict_base_price(sample_complete_spec_dict)
        assert isinstance(response, PricingResponse)
        assert response.predicted_base_price > 0

    def test_batch_prediction_multiple_vehicles(self, pricing_service: PricingService, sample_complete_spec, sample_minimal_spec):
        """Batch prediction returns corresponding list of PricingResponse objects."""
        batch = [sample_complete_spec, sample_minimal_spec]
        responses = pricing_service.predict_batch(batch)
        assert len(responses) == 2
        for r in responses:
            assert isinstance(r, PricingResponse)
            assert r.predicted_base_price > 0
            assert r.prediction_status == "SUCCESS"

    def test_batch_prediction_empty_list(self, pricing_service: PricingService):
        """Empty batch returns empty list without error."""
        assert pricing_service.predict_batch([]) == []

    def test_out_of_vocabulary_detection_and_warning(self, pricing_service: PricingService, sample_oov_spec):
        """Unseen vehicle brands/models populate is_out_of_vocabulary=True and advisory warning."""
        response = pricing_service.predict_base_price(sample_oov_spec)
        assert response.is_out_of_vocabulary is True
        assert response.out_of_vocabulary_warning is not None
        assert "Tesla" in response.out_of_vocabulary_warning
        assert "Model 3" in response.out_of_vocabulary_warning
        assert response.predicted_base_price > 0


class TestPricingServiceErrorHandling:
    """Tests failure scenarios, malformed inputs, and exception handling."""

    def test_invalid_specification_dict_raises_error(self, pricing_service: PricingService):
        """Malformed input dictionary raises InvalidSpecificationError."""
        bad_dict = {"brand": "Maruti"}  # Missing 6 required fields
        with pytest.raises(InvalidSpecificationError) as exc_info:
            pricing_service.predict_base_price(bad_dict)
        assert "validation failed" in str(exc_info.value).lower()

    def test_invalid_input_type_raises_error(self, pricing_service: PricingService):
        """Passing non-dict/non-VehicleSpecification raises InvalidSpecificationError."""
        with pytest.raises(InvalidSpecificationError):
            pricing_service.predict_base_price("invalid string input")  # type: ignore

    def test_batch_invalid_item_raises_error(self, pricing_service: PricingService, sample_complete_spec):
        """Batch with one invalid item raises InvalidSpecificationError."""
        bad_batch = [sample_complete_spec, {"invalid": "payload"}]
        with pytest.raises(InvalidSpecificationError) as exc_info:
            pricing_service.predict_batch(bad_batch)
        assert "index 1" in str(exc_info.value)

    def test_pipeline_inference_failure_raises_prediction_error(self, sample_complete_spec):
        """Mock pipeline raising exception causes service to raise PredictionError."""
        mock_pipeline = MagicMock()
        mock_pipeline.predict.side_effect = RuntimeError("CatBoost C++ inference crashed")
        mock_pipeline.feature_names_in_ = [
            "brand", "model", "vehicle_age", "km_driven", "seller_type",
            "fuel_type", "transmission_type", "mileage", "engine", "max_power", "seats"
        ]
        service = PricingService(pipeline=mock_pipeline, verify_hash=False)

        with pytest.raises(PredictionError) as exc_info:
            service.predict_base_price(sample_complete_spec)
        assert "inference execution failed" in str(exc_info.value)

    @pytest.mark.parametrize("invalid_output", [
        np.array([np.nan]),
        np.array([np.inf]),
        np.array([-np.inf]),
        np.array([-10.0]),  # expm1(-10) = -0.99995 -> non-positive INR price
    ])
    def test_non_finite_or_negative_output_raises_invalid_prediction_output_error(self, sample_complete_spec, invalid_output):
        """Non-finite or non-positive predictions raise InvalidPredictionOutputError."""
        mock_pipeline = MagicMock()
        mock_pipeline.predict.return_value = invalid_output
        mock_pipeline.feature_names_in_ = [
            "brand", "model", "vehicle_age", "km_driven", "seller_type",
            "fuel_type", "transmission_type", "mileage", "engine", "max_power", "seats"
        ]
        service = PricingService(pipeline=mock_pipeline, verify_hash=False)

        with pytest.raises(InvalidPredictionOutputError):
            service.predict_base_price(sample_complete_spec)
