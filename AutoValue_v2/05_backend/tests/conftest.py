"""
AutoValue v2 - Pytest Shared Fixtures & Configuration
File: AutoValue_v2/05_backend/tests/conftest.py
"""

from __future__ import annotations
import os
import sys
import json
import pytest
from typing import Any, Dict

# Ensure backend directory and project workspace are in sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

workspace_dir = os.path.dirname(os.path.dirname(backend_dir))
if workspace_dir not in sys.path:
    sys.path.insert(0, workspace_dir)

from schemas import VehicleSpecification, PricingResponse
from pricing_service import PricingService
from model_loader import DEFAULT_CATBOOST_MODEL_PATH, EXPECTED_CATBOOST_SHA256


@pytest.fixture(scope="session")
def pricing_service() -> PricingService:
    """Session-scoped PricingService instance with verified authentic model."""
    return PricingService(verify_hash=True)


@pytest.fixture
def sample_complete_spec_dict() -> Dict[str, Any]:
    """Valid complete vehicle specification dictionary (Maruti Swift)."""
    return {
        "brand": "Maruti",
        "model": "Swift",
        "vehicle_age": 5,
        "km_driven": 45000,
        "seller_type": "Individual",
        "fuel_type": "Petrol",
        "transmission_type": "Manual",
        "mileage": 21.21,
        "engine": 1197.0,
        "max_power": 81.8,
        "seats": 5.0,
    }


@pytest.fixture
def sample_complete_spec(sample_complete_spec_dict: Dict[str, Any]) -> VehicleSpecification:
    """Valid complete VehicleSpecification Pydantic instance."""
    return VehicleSpecification(**sample_complete_spec_dict)


@pytest.fixture
def sample_minimal_spec_dict() -> Dict[str, Any]:
    """Valid vehicle specification dictionary with optional numeric fields omitted."""
    return {
        "brand": "Hyundai",
        "model": "i20",
        "vehicle_age": 4,
        "km_driven": 25000,
        "seller_type": "Dealer",
        "fuel_type": "Diesel",
        "transmission_type": "Manual",
    }


@pytest.fixture
def sample_minimal_spec(sample_minimal_spec_dict: Dict[str, Any]) -> VehicleSpecification:
    """Valid VehicleSpecification instance with optional numeric fields omitted."""
    return VehicleSpecification(**sample_minimal_spec_dict)


@pytest.fixture
def sample_oov_spec_dict() -> Dict[str, Any]:
    """Out-of-vocabulary specification dictionary (unseen brand & model)."""
    return {
        "brand": "Tesla",
        "model": "Model 3",
        "vehicle_age": 2,
        "km_driven": 15000,
        "seller_type": "Individual",
        "fuel_type": "Electric",
        "transmission_type": "Automatic",
        "mileage": 15.0,
        "engine": 1000.0,
        "max_power": 283.0,
        "seats": 5.0,
    }


@pytest.fixture
def sample_oov_spec(sample_oov_spec_dict: Dict[str, Any]) -> VehicleSpecification:
    """Out-of-vocabulary VehicleSpecification Pydantic instance."""
    return VehicleSpecification(**sample_oov_spec_dict)


@pytest.fixture(scope="session")
def regression_baseline_data() -> Dict[str, Any]:
    """Loads the regression baseline dataset from regression_baseline.json."""
    baseline_path = os.path.join(os.path.dirname(__file__), "regression_baseline.json")
    with open(baseline_path, "r", encoding="utf-8") as f:
        return json.load(f)
