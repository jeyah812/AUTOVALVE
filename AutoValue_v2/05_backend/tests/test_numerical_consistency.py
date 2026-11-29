"""
AutoValue v2 - Numerical Consistency & Governance Invariants Unit Tests
File: AutoValue_v2/05_backend/tests/test_numerical_consistency.py
"""

from __future__ import annotations
import pytest
import numpy as np
from pricing_service import PricingService
from schemas import VehicleSpecification


class TestNumericalConsistency:
    """Verifies batch-vs-single equality and mathematical inversion identity."""

    @pytest.mark.parametrize("spec_dict", [
        {
            "brand": "Maruti", "model": "Alto", "vehicle_age": 6, "km_driven": 50000,
            "seller_type": "Individual", "fuel_type": "Petrol", "transmission_type": "Manual",
            "mileage": 22.05, "engine": 796.0, "max_power": 47.3, "seats": 5.0
        },
        {
            "brand": "Hyundai", "model": "Creta", "vehicle_age": 3, "km_driven": 30000,
            "seller_type": "Dealer", "fuel_type": "Diesel", "transmission_type": "Automatic",
            "mileage": 18.5, "engine": 1493.0, "max_power": 113.4, "seats": 5.0
        },
        {
            "brand": "Toyota", "model": "Innova", "vehicle_age": 7, "km_driven": 120000,
            "seller_type": "Individual", "fuel_type": "Diesel", "transmission_type": "Manual",
            "mileage": 12.8, "engine": 2494.0, "max_power": 102.0, "seats": 7.0
        },
        {
            "brand": "BMW", "model": "3 Series", "vehicle_age": 5, "km_driven": 40000,
            "seller_type": "Dealer", "fuel_type": "Diesel", "transmission_type": "Automatic",
            "mileage": 19.6, "engine": 1995.0, "max_power": 187.7, "seats": 5.0
        },
        {
            "brand": "Honda", "model": "CR-V", "vehicle_age": 4, "km_driven": 35000,
            "seller_type": "Dealer", "fuel_type": "Petrol", "transmission_type": "Automatic",
            "mileage": 14.4, "engine": 1997.0, "max_power": 151.8, "seats": 5.0
        },
    ])
    def test_batch_vs_single_exact_numerical_equality(self, pricing_service: PricingService, spec_dict):
        """Batch prediction produces identical predicted_base_price and log_prediction as single prediction."""
        single_resp = pricing_service.predict_base_price(spec_dict)
        batch_resp = pricing_service.predict_batch([spec_dict])[0]

        assert single_resp.predicted_base_price == batch_resp.predicted_base_price
        assert single_resp.log_prediction == batch_resp.log_prediction
        assert abs(single_resp.predicted_base_price - batch_resp.predicted_base_price) < 1e-4

    @pytest.mark.parametrize("price_inr", [
        10000.0,
        50000.0,
        247120.21,
        469292.63,
        1250000.0,
        5000000.0,
        25000000.0,
        100000000.0,
    ])
    def test_target_transformation_mathematical_exactness(self, price_inr):
        """expm1(log1p(x)) == x numerical inversion identity verified across INR spectrum."""
        log_price = np.log1p(price_inr)
        inverted = np.expm1(log_price)
        assert abs(inverted - price_inr) < 1e-4, f"Identity failed for INR {price_inr}: got {inverted}"


class TestGovernanceInvariants:
    """Verifies strict adherence to zero-fabrication and calibration invariants."""

    def test_confidence_intervals_remain_strictly_none(self, pricing_service: PricingService, sample_complete_spec):
        """Confidence interval bounds remain None with status PENDING_EMPIRICAL_CALIBRATION."""
        response = pricing_service.predict_base_price(sample_complete_spec)
        assert response.confidence_interval_lower_bound is None
        assert response.confidence_interval_upper_bound is None
        assert response.confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"

    def test_currency_strictly_inr(self, pricing_service: PricingService, sample_complete_spec):
        """Currency is strictly INR."""
        response = pricing_service.predict_base_price(sample_complete_spec)
        assert response.currency == "INR"

    def test_latency_measured_and_positive(self, pricing_service: PricingService, sample_complete_spec):
        """Latency is non-negative and properly labeled as inference_time_ms."""
        response = pricing_service.predict_base_price(sample_complete_spec)
        assert response.inference_time_ms > 0.0
        assert isinstance(response.inference_time_ms, float)
