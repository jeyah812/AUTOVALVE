"""
AutoValue v2 - Comprehensive Pricing Engine Verification Test Script
File: AutoValue_v2/05_backend/test_pricing_engine.py
"""

import sys
import os
import json
import numpy as np

# Add backend directory to sys.path for direct imports
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_dir)

# Also ensure workspace root is in sys.path
workspace_root = os.path.abspath(os.path.join(backend_dir, "..", ".."))
sys.path.insert(0, workspace_root)

from schemas import (
    VehicleSpecification,
    PricingResponse,
    CATBOOST_PIPELINE_FEATURE_ORDER,
    BRAND_LOOKUP,
    MODEL_LOOKUP,
)
from exceptions import (
    PricingEngineError,
    ModelNotFoundError,
    ModelIntegrityError,
    InvalidSpecificationError,
    PredictionError,
)
from model_loader import (
    load_catboost_model,
    verify_model_hash,
    compute_file_sha256,
    EXPECTED_CATBOOST_SHA256,
    DEFAULT_CATBOOST_MODEL_PATH,
)
from pricing_service import PricingService


def run_all_tests():
    print("=" * 80)
    print("      AUTOVALLUE V2 - PHASE 6A CORE PRICING ENGINE VERIFICATION SUITE       ")
    print("=" * 80)

    # --------------------------------------------------------------------------
    # TEST 1: Model Artifact Verification & Cryptographic Fingerprint
    # --------------------------------------------------------------------------
    print("\n[TEST 1] Verifying CatBoost model artifact existence and cryptographic hash...")
    assert os.path.exists(DEFAULT_CATBOOST_MODEL_PATH), f"Model not found at {DEFAULT_CATBOOST_MODEL_PATH}"
    file_size = os.path.getsize(DEFAULT_CATBOOST_MODEL_PATH)
    calculated_hash = compute_file_sha256(DEFAULT_CATBOOST_MODEL_PATH)
    print(f"  Artifact Path:   {DEFAULT_CATBOOST_MODEL_PATH}")
    print(f"  Artifact Size:   {file_size:,} bytes ({file_size / (1024*1024):.2f} MB)")
    print(f"  Calculated Hash: {calculated_hash}")
    print(f"  Expected Hash:   {EXPECTED_CATBOOST_SHA256}")
    assert calculated_hash == EXPECTED_CATBOOST_SHA256, "SHA-256 hash mismatch!"
    assert verify_model_hash(DEFAULT_CATBOOST_MODEL_PATH, EXPECTED_CATBOOST_SHA256) is True
    print("  -> TEST 1 PASSED: Cryptographic integrity 100% verified.")

    # --------------------------------------------------------------------------
    # TEST 2: Model Loading & Pipeline Structure
    # --------------------------------------------------------------------------
    print("\n[TEST 2] Loading CatBoost pipeline via model_loader...")
    pipeline = load_catboost_model(DEFAULT_CATBOOST_MODEL_PATH, verify_hash=True)
    assert hasattr(pipeline, "predict"), "Loaded pipeline does not have predict method"
    assert hasattr(pipeline, "feature_names_in_"), "Pipeline missing feature_names_in_"
    actual_features = list(pipeline.feature_names_in_)
    print(f"  Pipeline Steps:  {[s[0] for s in pipeline.steps]}")
    print(f"  Features In:     {actual_features}")
    assert actual_features == CATBOOST_PIPELINE_FEATURE_ORDER, "Feature order mismatch!"
    print("  -> TEST 2 PASSED: Pipeline loaded and feature ordering confirmed.")

    # --------------------------------------------------------------------------
    # TEST 3: Error Handling on Model Loading (Missing & Corrupt Files)
    # --------------------------------------------------------------------------
    print("\n[TEST 3] Testing error handling for missing and invalid model paths...")
    try:
        load_catboost_model("non_existent_model_123.pkl", verify_hash=True)
        assert False, "Failed to raise ModelNotFoundError for missing file"
    except ModelNotFoundError as e:
        print(f"  Caught expected ModelNotFoundError: {type(e).__name__}")

    try:
        verify_model_hash(DEFAULT_CATBOOST_MODEL_PATH, expected_hash="0000000000000000000000000000000000000000000000000000000000000000")
        assert False, "Failed to raise ModelIntegrityError on wrong hash"
    except ModelIntegrityError as e:
        print(f"  Caught expected ModelIntegrityError: {type(e).__name__}")
    print("  -> TEST 3 PASSED: Model loading errors safely handled.")

    # --------------------------------------------------------------------------
    # TEST 4: Category Normalization Integrity (Brand & Model Vocabulary)
    # --------------------------------------------------------------------------
    print("\n[TEST 4] Testing category normalization against trained OneHotEncoder vocabulary...")
    # Brands that have uppercase or special casing: BMW, MG, ISUZU, Mercedes-Benz
    assert VehicleSpecification(brand="bmw", model="3 Series", vehicle_age=5, km_driven=40000, seller_type="Dealer", fuel_type="Diesel", transmission_type="Automatic").brand == "BMW"
    assert VehicleSpecification(brand="BMW", model="3 Series", vehicle_age=5, km_driven=40000, seller_type="Dealer", fuel_type="Diesel", transmission_type="Automatic").brand == "BMW"
    assert VehicleSpecification(brand="mg", model="Hector", vehicle_age=2, km_driven=20000, seller_type="Individual", fuel_type="Petrol", transmission_type="Manual").brand == "MG"
    # Models with lowercase or special casing: i20, i10, CR-V, XUV500, redi-GO
    assert VehicleSpecification(brand="Hyundai", model="i20", vehicle_age=3, km_driven=25000, seller_type="Dealer", fuel_type="Diesel", transmission_type="Manual").model == "i20"
    assert VehicleSpecification(brand="Hyundai", model="I20", vehicle_age=3, km_driven=25000, seller_type="Dealer", fuel_type="Diesel", transmission_type="Manual").model == "i20"
    assert VehicleSpecification(brand="Honda", model="cr-v", vehicle_age=4, km_driven=35000, seller_type="Dealer", fuel_type="Petrol", transmission_type="Automatic").model == "CR-V"
    assert VehicleSpecification(brand="Mahindra", model="xuv500", vehicle_age=5, km_driven=60000, seller_type="Individual", fuel_type="Diesel", transmission_type="Manual").model == "XUV500"
    print("  Canonical resolution verified: 'bmw' -> 'BMW', 'I20' -> 'i20', 'cr-v' -> 'CR-V', 'xuv500' -> 'XUV500'")
    print("  -> TEST 4 PASSED: Category normalization preserves valid OneHotEncoder categories.")

    # --------------------------------------------------------------------------
    # TEST 5: VehicleSpecification Schema Validation (Valid Inputs & NaN mapping)
    # --------------------------------------------------------------------------
    print("\n[TEST 5] Testing VehicleSpecification schema with complete and optional specifications...")
    spec_full = VehicleSpecification(
        brand="Maruti",
        model="Swift",
        vehicle_age=5,
        km_driven=45000,
        seller_type="Individual",
        fuel_type="Petrol",
        transmission_type="Manual",
        mileage=21.21,
        engine=1197.0,
        max_power=81.80,
        seats=5.0
    )
    df_full = spec_full.to_catboost_dataframe()
    assert list(df_full.columns) == CATBOOST_PIPELINE_FEATURE_ORDER
    assert df_full["brand"].iloc[0] == "Maruti"
    assert df_full["mileage"].iloc[0] == 21.21

    spec_opt = VehicleSpecification(
        brand="Hyundai",
        model="i20",
        vehicle_age=3,
        km_driven=25000,
        seller_type="Dealer",
        fuel_type="Diesel",
        transmission_type="Manual"
    )
    df_opt = spec_opt.to_catboost_dataframe()
    assert list(df_opt.columns) == CATBOOST_PIPELINE_FEATURE_ORDER
    assert np.isnan(df_opt["mileage"].iloc[0]), "Omitted mileage must be NaN"
    assert np.isnan(df_opt["engine"].iloc[0]), "Omitted engine must be NaN"
    assert np.isnan(df_opt["max_power"].iloc[0]), "Omitted max_power must be NaN"
    assert np.isnan(df_opt["seats"].iloc[0]), "Omitted seats must be NaN"

    # Clean dict check for JSON serialization
    clean_dict = spec_opt.to_clean_dict()
    assert clean_dict["mileage"] is None
    assert clean_dict["engine"] is None
    print("  to_clean_dict() correctly sets None for JSON compliance.")
    print("  to_catboost_dataframe() correctly sets np.nan for model SimpleImputer.")
    print("  -> TEST 5 PASSED: Dual dictionary/DataFrame representation validated.")

    # --------------------------------------------------------------------------
    # TEST 6: Fail-Fast Input Validation on Boundary and Type Violations
    # --------------------------------------------------------------------------
    print("\n[TEST 6] Testing fail-fast input validation on boundary and type violations...")
    from pydantic import ValidationError

    try:
        VehicleSpecification(model="Swift", vehicle_age=5, km_driven=45000, seller_type="Individual", fuel_type="Petrol", transmission_type="Manual")
        assert False, "Should fail on missing brand"
    except ValidationError:
        pass

    try:
        VehicleSpecification(brand="Maruti", model="Swift", vehicle_age=45, km_driven=45000, seller_type="Individual", fuel_type="Petrol", transmission_type="Manual")
        assert False, "Should fail on vehicle_age > 30"
    except ValidationError:
        pass

    try:
        VehicleSpecification(brand="Maruti", model="Swift", vehicle_age=5, km_driven=-100, seller_type="Individual", fuel_type="Petrol", transmission_type="Manual")
        assert False, "Should fail on negative km_driven"
    except ValidationError:
        pass

    try:
        VehicleSpecification(brand="Maruti", model="Swift", vehicle_age=5, km_driven=45000, seller_type="Individual", fuel_type="Hydrogen", transmission_type="Manual")
        assert False, "Should fail on invalid fuel_type"
    except ValidationError:
        pass

    try:
        VehicleSpecification(brand="Maruti", model="Swift", vehicle_age=5, km_driven=45000, seller_type="Individual", fuel_type="Petrol", transmission_type="Manual", extra_junk=123)
        assert False, "Should fail on extra fields"
    except ValidationError:
        pass
    print("  -> TEST 6 PASSED: Strict boundary, domain, and type validations verified.")

    # --------------------------------------------------------------------------
    # TEST 7: PricingService Single Prediction & JSON Compliance
    # --------------------------------------------------------------------------
    print("\n[TEST 7] Testing PricingService single prediction and strict JSON serialization...")
    service = PricingService(verify_hash=True)
    response_opt = service.predict_base_price(spec_opt)

    print(f"  Evaluated Vehicle:  {spec_opt.brand} {spec_opt.model}")
    print(f"  Predicted Price:    INR {response_opt.predicted_base_price:,.2f}")
    print(f"  Log Prediction:     {response_opt.log_prediction}")
    print(f"  Latency:            {response_opt.inference_time_ms} ms")

    # Verify JSON serialization safety (MUST NOT raise ValueError on allow_nan=False)
    dumped_dict = response_opt.model_dump()
    json_str_strict = json.dumps(dumped_dict, allow_nan=False)
    assert "null" in json_str_strict, "Missing values must serialize as null"
    assert "NaN" not in json_str_strict, "NaN must not appear in JSON string"
    json_pydantic = response_opt.model_dump_json()
    assert "null" in json_pydantic
    print("  Strict JSON serialization (allow_nan=False) succeeded without NaN.")
    print("  -> TEST 7 PASSED: Single prediction and strict JSON compliance verified.")

    # --------------------------------------------------------------------------
    # TEST 8: Log-to-INR Inversion Mathematical Identity Check
    # --------------------------------------------------------------------------
    print("\n[TEST 8] Verifying log1p to expm1 mathematical inversion identity...")
    sample_prices = [50000.0, 469292.63, 1250000.0, 5000000.0, 25000000.0]
    for p in sample_prices:
        log_p = np.log1p(p)
        inv_p = np.expm1(log_p)
        assert abs(inv_p - p) < 1e-4, f"Inversion mismatch for {p}: got {inv_p}"
    print("  expm1(log1p(p)) == p verified across ₹ 50k to ₹ 2.5 Crore.")
    print("  -> TEST 8 PASSED: Target transformation mathematically exact.")

    # --------------------------------------------------------------------------
    # TEST 9: Batch vs Single Prediction Exact Numerical Equality
    # --------------------------------------------------------------------------
    print("\n[TEST 9] Verifying exact numerical equality between batch and single predictions...")
    batch_specs = [
        {"brand": "Maruti", "model": "Alto", "vehicle_age": 6, "km_driven": 50000, "seller_type": "Individual", "fuel_type": "Petrol", "transmission_type": "Manual", "mileage": 22.05, "engine": 796.0, "max_power": 47.3, "seats": 5.0},
        {"brand": "Hyundai", "model": "Creta", "vehicle_age": 3, "km_driven": 30000, "seller_type": "Dealer", "fuel_type": "Diesel", "transmission_type": "Automatic", "mileage": 18.5, "engine": 1493.0, "max_power": 113.4, "seats": 5.0},
        {"brand": "Toyota", "model": "Innova", "vehicle_age": 7, "km_driven": 120000, "seller_type": "Individual", "fuel_type": "Diesel", "transmission_type": "Manual", "mileage": 12.8, "engine": 2494.0, "max_power": 102.0, "seats": 7.0},
        {"brand": "BMW", "model": "3 Series", "vehicle_age": 5, "km_driven": 40000, "seller_type": "Dealer", "fuel_type": "Diesel", "transmission_type": "Automatic", "mileage": 19.6, "engine": 1995.0, "max_power": 187.7, "seats": 5.0},
        {"brand": "Honda", "model": "CR-V", "vehicle_age": 4, "km_driven": 35000, "seller_type": "Dealer", "fuel_type": "Petrol", "transmission_type": "Automatic", "mileage": 14.4, "engine": 1997.0, "max_power": 151.8, "seats": 5.0},
    ]

    batch_responses = service.predict_batch(batch_specs)
    single_responses = [service.predict_base_price(s) for s in batch_specs]

    assert len(batch_responses) == len(single_responses)
    for i in range(len(batch_specs)):
        b_p = batch_responses[i].predicted_base_price
        s_p = single_responses[i].predicted_base_price
        b_log = batch_responses[i].log_prediction
        s_log = single_responses[i].log_prediction
        print(f"  Item {i+1} ({batch_specs[i]['brand']} {batch_specs[i]['model']}): Batch = ₹ {b_p:,.2f} | Single = ₹ {s_p:,.2f} | Diff = {abs(b_p - s_p)}")
        assert b_p == s_p, f"Batch and single price mismatch at index {i}"
        assert b_log == s_log, f"Batch and single log prediction mismatch at index {i}"
    print("  -> TEST 9 PASSED: Batch and single predictions match to the exact penny.")

    # --------------------------------------------------------------------------
    # TEST 10: Governance Invariants & Latency Label Verification
    # --------------------------------------------------------------------------
    print("\n[TEST 10] Checking strict governance invariants and latency labeling...")
    for r in batch_responses:
        assert r.predicted_base_price > 0
        assert r.confidence_interval_lower_bound is None
        assert r.confidence_interval_upper_bound is None
        assert r.confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"
        assert r.model_identifier == "catboost_price_model_v1_0191ad31"
        assert r.inference_time_ms >= 0.0
        assert isinstance(r.inference_time_ms, float)
    print(f"  Batch average latency per vehicle: {batch_responses[0].inference_time_ms:.2f} ms")
    print("  -> TEST 10 PASSED: Governance invariants and latency labels verified.")

    print("\n" + "=" * 80)
    print("       ALL 10 VERIFICATION TESTS PASSED SUCCESSFULLY WITH ZERO ERRORS        ")
    print("=" * 80)


if __name__ == "__main__":
    run_all_tests()
