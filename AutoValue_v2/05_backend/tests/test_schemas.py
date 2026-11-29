"""
AutoValue v2 - Comprehensive Pydantic Schema Unit Tests
File: AutoValue_v2/05_backend/tests/test_schemas.py
"""

from __future__ import annotations
import math
import pytest
import numpy as np
from pydantic import ValidationError

from schemas import (
    VehicleSpecification,
    PricingResponse,
    CATBOOST_PIPELINE_FEATURE_ORDER,
    BRAND_LOOKUP,
    MODEL_LOOKUP,
)


class TestVehicleSpecificationValidation:
    """Tests input validation, domain rules, and boundaries for VehicleSpecification."""

    def test_valid_complete_specification(self, sample_complete_spec_dict):
        """Complete valid specification instantiates successfully with exact values."""
        spec = VehicleSpecification(**sample_complete_spec_dict)
        assert spec.brand == "Maruti"
        assert spec.model == "Swift"
        assert spec.vehicle_age == 5
        assert spec.km_driven == 45000
        assert spec.seller_type == "Individual"
        assert spec.fuel_type == "Petrol"
        assert spec.transmission_type == "Manual"
        assert spec.mileage == 21.21
        assert spec.engine == 1197.0
        assert spec.max_power == 81.8
        assert spec.seats == 5.0

    def test_missing_optional_specs_default_to_none(self, sample_minimal_spec_dict):
        """Omitted optional specs default to None without validation errors."""
        spec = VehicleSpecification(**sample_minimal_spec_dict)
        assert spec.mileage is None
        assert spec.engine is None
        assert spec.max_power is None
        assert spec.seats is None

    def test_to_clean_dict_serialization_safety(self, sample_minimal_spec):
        """to_clean_dict preserves None for omitted optional specs (safe for RFC 8259 JSON)."""
        clean = sample_minimal_spec.to_clean_dict()
        assert clean["mileage"] is None
        assert clean["engine"] is None
        assert clean["max_power"] is None
        assert clean["seats"] is None
        assert clean["brand"] == "Hyundai"
        assert clean["model"] == "i20"

    def test_to_catboost_dict_maps_none_to_nan(self, sample_minimal_spec):
        """to_catboost_dict maps omitted optional specs to np.nan for pipeline median imputation."""
        cb_dict = sample_minimal_spec.to_catboost_dict()
        assert math.isnan(cb_dict["mileage"])
        assert math.isnan(cb_dict["engine"])
        assert math.isnan(cb_dict["max_power"])
        assert math.isnan(cb_dict["seats"])
        assert list(cb_dict.keys()) == CATBOOST_PIPELINE_FEATURE_ORDER

    def test_to_catboost_dataframe_structure(self, sample_complete_spec):
        """to_catboost_dataframe produces DataFrame with exact columns and feature order."""
        df = sample_complete_spec.to_catboost_dataframe()
        assert df.shape == (1, 11)
        assert list(df.columns) == CATBOOST_PIPELINE_FEATURE_ORDER
        assert df["brand"].iloc[0] == "Maruti"
        assert df["km_driven"].iloc[0] == 45000

    @pytest.mark.parametrize("missing_field", [
        "brand",
        "model",
        "vehicle_age",
        "km_driven",
        "seller_type",
        "fuel_type",
        "transmission_type",
    ])
    def test_missing_required_fields_raise_validation_error(self, sample_complete_spec_dict, missing_field):
        """Omitting any of the 7 required operational specifications raises ValidationError."""
        payload = dict(sample_complete_spec_dict)
        del payload[missing_field]
        with pytest.raises(ValidationError):
            VehicleSpecification(**payload)

    @pytest.mark.parametrize("field,invalid_type_val", [
        ("vehicle_age", "five_years"),
        ("km_driven", "fifty_thousand"),
        ("mileage", "twenty_kmpl"),
        ("engine", "fifteen_hundred_cc"),
        ("max_power", "eighty_bhp"),
        ("seats", "five_seats"),
        ("brand", 12345),
        ("model", ["Swift"]),
    ])
    def test_invalid_data_types_raise_validation_error(self, sample_complete_spec_dict, field, invalid_type_val):
        """Supplying invalid data types raises ValidationError."""
        payload = dict(sample_complete_spec_dict)
        payload[field] = invalid_type_val
        with pytest.raises(ValidationError):
            VehicleSpecification(**payload)

    @pytest.mark.parametrize("valid_boundary_field,valid_val", [
        ("vehicle_age", 0),
        ("vehicle_age", 30),
        ("km_driven", 100),
        ("km_driven", 1_000_000),
        ("mileage", 1.0),
        ("mileage", 60.0),
        ("engine", 500.0),
        ("engine", 8000.0),
        ("max_power", 15.0),
        ("max_power", 1000.0),
        ("seats", 2.0),
        ("seats", 14.0),
    ])
    def test_valid_boundary_values_accepted(self, sample_complete_spec_dict, valid_boundary_field, valid_val):
        """Values exactly at boundary limits validate successfully."""
        payload = dict(sample_complete_spec_dict)
        payload[valid_boundary_field] = valid_val
        spec = VehicleSpecification(**payload)
        assert getattr(spec, valid_boundary_field) == valid_val

    @pytest.mark.parametrize("invalid_boundary_field,invalid_val", [
        ("vehicle_age", -1),
        ("vehicle_age", 31),
        ("km_driven", 99),
        ("km_driven", 1_000_001),
        ("mileage", 0.5),
        ("mileage", 65.0),
        ("engine", 450.0),
        ("engine", 8500.0),
        ("max_power", 10.0),
        ("max_power", 1200.0),
        ("seats", 1.0),
        ("seats", 15.0),
    ])
    def test_out_of_bound_values_raise_validation_error(self, sample_complete_spec_dict, invalid_boundary_field, invalid_val):
        """Values exceeding boundary limits raise ValidationError."""
        payload = dict(sample_complete_spec_dict)
        payload[invalid_boundary_field] = invalid_val
        with pytest.raises(ValidationError):
            VehicleSpecification(**payload)

    @pytest.mark.parametrize("categorical_field,invalid_cat_val", [
        ("seller_type", "Auction"),
        ("seller_type", "Broker"),
        ("fuel_type", "Nuclear"),
        ("fuel_type", "Solar"),
        ("fuel_type", "Hydrogen"),
        ("transmission_type", "CVT"),
        ("transmission_type", "DCT"),
        ("transmission_type", "Semi-Automatic"),
    ])
    def test_invalid_categorical_domains_rejected(self, sample_complete_spec_dict, categorical_field, invalid_cat_val):
        """Unsupported categorical choices raise ValidationError."""
        payload = dict(sample_complete_spec_dict)
        payload[categorical_field] = invalid_cat_val
        with pytest.raises(ValidationError):
            VehicleSpecification(**payload)

    def test_extra_fields_forbidden(self, sample_complete_spec_dict):
        """Passing extra unexpected fields raises ValidationError due to extra='forbid'."""
        payload = dict(sample_complete_spec_dict)
        payload["accidents_reported"] = 0
        payload["color"] = "Pearl White"
        with pytest.raises(ValidationError):
            VehicleSpecification(**payload)


class TestCanonicalCategoryResolution:
    """Tests case-insensitive resolution of brand and model names to OneHotEncoder vocabulary."""

    @pytest.mark.parametrize("input_brand,expected_canonical", [
        ("bmw", "BMW"),
        ("BMW", "BMW"),
        ("Bmw", "BMW"),
        ("mg", "MG"),
        ("MG", "MG"),
        ("isuzu", "Isuzu"),
        ("mercedes-benz", "Mercedes-Benz"),
        ("MERCEDES-BENZ", "Mercedes-Benz"),
        ("mercedes-amg", "Mercedes-AMG"),
        ("maruti", "Maruti"),
        ("MARUTI", "Maruti"),
        ("hyundai", "Hyundai"),
        ("tata", "Tata"),
    ])
    def test_canonical_brand_resolution(self, sample_complete_spec_dict, input_brand, expected_canonical):
        """Brand names resolve to canonical casing preserving uppercase/special characters."""
        payload = dict(sample_complete_spec_dict)
        payload["brand"] = input_brand
        spec = VehicleSpecification(**payload)
        assert spec.brand == expected_canonical

    @pytest.mark.parametrize("input_model,expected_canonical", [
        ("i20", "i20"),
        ("I20", "i20"),
        ("i10", "i10"),
        ("cr-v", "CR-V"),
        ("CR-V", "CR-V"),
        ("xuv500", "XUV500"),
        ("XUV500", "XUV500"),
        ("xuv300", "XUV300"),
        ("c-class", "C-Class"),
        ("f-pace", "F-PACE"),
        ("wr-v", "WR-V"),
        ("kuv100", "KUV100"),
        ("swift", "Swift"),
        ("SWIFT", "Swift"),
        ("city", "City"),
        ("creta", "Creta"),
        ("innova", "Innova"),
        ("fortuner", "Fortuner"),
    ])
    def test_canonical_model_resolution(self, sample_complete_spec_dict, input_model, expected_canonical):
        """Model names resolve to canonical casing preserving lowercase/special characters."""
        payload = dict(sample_complete_spec_dict)
        payload["model"] = input_model
        spec = VehicleSpecification(**payload)
        assert spec.model == expected_canonical


class TestOutOfVocabularyMetadata:
    """Tests out-of-vocabulary flags on VehicleSpecification."""

    def test_known_brand_and_model(self, sample_complete_spec):
        """Maruti Swift is a known brand and known model."""
        assert sample_complete_spec.is_known_brand is True
        assert sample_complete_spec.is_known_model is True
        assert sample_complete_spec.is_out_of_vocabulary is False

    def test_unknown_brand_and_model(self, sample_oov_spec):
        """Tesla Model 3 is an unknown brand and unknown model."""
        assert sample_oov_spec.is_known_brand is False
        assert sample_oov_spec.is_known_model is False
        assert sample_oov_spec.is_out_of_vocabulary is True

    def test_known_brand_unknown_model(self, sample_complete_spec_dict):
        """Maruti CyberTruck is a known brand with unknown model."""
        payload = dict(sample_complete_spec_dict)
        payload["model"] = "CyberTruck"
        spec = VehicleSpecification(**payload)
        assert spec.is_known_brand is True
        assert spec.is_known_model is False
        assert spec.is_out_of_vocabulary is True

    def test_unknown_brand_known_model(self, sample_complete_spec_dict):
        """FutureMotors Swift is an unknown brand with known model string."""
        payload = dict(sample_complete_spec_dict)
        payload["brand"] = "FutureMotors"
        spec = VehicleSpecification(**payload)
        assert spec.is_known_brand is False
        assert spec.is_known_model is True
        assert spec.is_out_of_vocabulary is True


class TestPricingResponseSchema:
    """Tests validation and governance rules of PricingResponse."""

    def test_valid_pricing_response(self, sample_complete_spec):
        """PricingResponse instantiates cleanly with required fields."""
        resp = PricingResponse(
            predicted_base_price=469292.63,
            currency="INR",
            model_identifier="catboost_price_model_v1_0191ad31",
            prediction_status="SUCCESS",
            confidence_interval_lower_bound=None,
            confidence_interval_upper_bound=None,
            confidence_interval_status="PENDING_EMPIRICAL_CALIBRATION",
            is_out_of_vocabulary=False,
            out_of_vocabulary_warning=None,
            features_used=sample_complete_spec.to_clean_dict(),
            inference_time_ms=71.5,
            log_prediction=13.058984,
        )
        assert resp.predicted_base_price == 469292.63
        assert resp.currency == "INR"
        assert resp.confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"
        assert resp.confidence_interval_lower_bound is None
        assert resp.confidence_interval_upper_bound is None

    def test_non_positive_price_rejected(self, sample_complete_spec):
        """Zero or negative predicted_base_price raises ValidationError."""
        with pytest.raises(ValidationError):
            PricingResponse(
                predicted_base_price=0.0,
                currency="INR",
                model_identifier="catboost_price_model_v1_0191ad31",
                prediction_status="SUCCESS",
                confidence_interval_status="PENDING_EMPIRICAL_CALIBRATION",
                features_used=sample_complete_spec.to_clean_dict(),
                inference_time_ms=10.0,
                log_prediction=0.0,
            )

    def test_non_inr_currency_rejected(self, sample_complete_spec):
        """Non-INR currency raises ValidationError."""
        with pytest.raises(ValidationError):
            PricingResponse(
                predicted_base_price=500000.0,
                currency="USD",
                model_identifier="catboost_price_model_v1_0191ad31",
                prediction_status="SUCCESS",
                confidence_interval_status="PENDING_EMPIRICAL_CALIBRATION",
                features_used=sample_complete_spec.to_clean_dict(),
                inference_time_ms=10.0,
                log_prediction=13.12,
            )
