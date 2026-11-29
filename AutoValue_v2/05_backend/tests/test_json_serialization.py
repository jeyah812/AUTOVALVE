"""
AutoValue v2 - Strict JSON Serialization Unit Tests
File: AutoValue_v2/05_backend/tests/test_json_serialization.py
"""

from __future__ import annotations
import json
import pytest
from pricing_service import PricingService
from schemas import VehicleSpecification, PricingResponse


class TestJsonSerialization:
    """Verifies RFC 8259 strict JSON compliance without NaN or Infinity."""

    def test_complete_spec_response_strict_json(self, pricing_service: PricingService, sample_complete_spec):
        """PricingResponse for complete spec serializes cleanly via allow_nan=False."""
        response = pricing_service.predict_base_price(sample_complete_spec)
        data = response.model_dump()

        # Strict JSON dump (raises ValueError if NaN or Infinity is present)
        json_str = json.dumps(data, allow_nan=False)
        assert "NaN" not in json_str
        assert "Infinity" not in json_str

        # Roundtrip parse
        reloaded = json.loads(json_str)
        assert reloaded["predicted_base_price"] == response.predicted_base_price
        assert reloaded["currency"] == "INR"

    def test_minimal_spec_response_strict_json(self, pricing_service: PricingService, sample_minimal_spec):
        """PricingResponse with omitted optional specs serializes None as null (not NaN)."""
        response = pricing_service.predict_base_price(sample_minimal_spec)
        data = response.model_dump()

        # Strict JSON serialization check
        json_str = json.dumps(data, allow_nan=False)
        assert "NaN" not in json_str
        assert "Infinity" not in json_str
        assert "null" in json_str

        # Verify omitted features are literally null
        reloaded = json.loads(json_str)
        features = reloaded["features_used"]
        assert features["mileage"] is None
        assert features["engine"] is None
        assert features["max_power"] is None
        assert features["seats"] is None

    def test_pydantic_model_dump_json(self, pricing_service: PricingService, sample_complete_spec, sample_minimal_spec):
        """Pydantic model_dump_json produces valid RFC 8259 JSON for both complete and minimal specs."""
        for spec in [sample_complete_spec, sample_minimal_spec]:
            resp = pricing_service.predict_base_price(spec)
            pydantic_json = resp.model_dump_json()
            assert "NaN" not in pydantic_json
            parsed = json.loads(pydantic_json)
            assert parsed["prediction_status"] == "SUCCESS"
            assert parsed["model_identifier"] == pricing_service.MODEL_IDENTIFIER

    def test_batch_response_strict_json(self, pricing_service: PricingService, sample_complete_spec, sample_minimal_spec):
        """Batch predictions list serializes strictly without non-standard JSON tokens."""
        batch = [sample_complete_spec, sample_minimal_spec]
        responses = pricing_service.predict_batch(batch)
        dumped_list = [r.model_dump() for r in responses]

        json_str = json.dumps(dumped_list, allow_nan=False)
        assert "NaN" not in json_str
        parsed = json.loads(json_str)
        assert len(parsed) == 2
