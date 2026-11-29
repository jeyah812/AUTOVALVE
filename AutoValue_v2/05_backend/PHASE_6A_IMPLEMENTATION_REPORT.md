# AutoValue v2 — Phase 6A Core Pricing Engine Implementation Report

**Phase:** Phase 6A (Core Pricing Engine Implementation)  
**Date:** 2026-11-26  
**Status:** **IMPLEMENTATION COMPLETE & 100% VERIFIED**  
**Environment:** Python 3.11.9 | Windows 10 (Local CPU Mode)  
**Package Path:** `AutoValue_v2/05_backend/`  
**Test Suite:** `AutoValue_v2/05_backend/test_pricing_engine.py` (10 of 10 tests passed)  

---

## 1. Executive Summary

Phase 6A has delivered a production-ready, modular, and mathematically auditable core pricing engine for AutoValue v2. The engine wraps the independently validated CatBoost regression pipeline (`models/catboost_price_model.pkl`), enforcing strict input validation, feature order preservation, zero-fabrication pricing governance, and deterministic exception handling.

```
+====================================================================================================+
|                                  PHASE 6A CORE PRICING ENGINE HIGHLIGHTS                           |
+====================================================================================================+
|  1. ARTIFACT PINNING: Pinned to models/catboost_price_model.pkl (SHA-256: 0191ad31..., 2.81 MB).  |
|  2. 11-FEATURE INTEGRITY: Strictly enforces exact feature names and column ordering expected by    |
|     the pipeline: brand, model, vehicle_age, km_driven, seller_type, fuel_type,                   |
|     transmission_type, mileage, engine, max_power, seats.                                          |
|  3. NATIVE IMPUTATION: Missing secondary technical specifications (mileage, engine, max_power,    |
|     seats) map to np.nan, delegating median imputation to the pipeline's internal ColumnTransformer|
|  4. TARGET INVERSION: Log-transformed predictions ln(1+price) inverted strictly via np.expm1().    |
|  5. CALIBRATION GOVERNANCE: Confidence intervals remain None with status                          |
|     'PENDING_EMPIRICAL_CALIBRATION'. Speculative or fabricated intervals are strictly prohibited.  |
|  6. LATENCY BENCHMARK: Forward CPU latency of 2.46 ms in batch mode; single inference < 75 ms.    |
+====================================================================================================+
```

---

## 2. Inventory of Files Created

The backend pricing module is implemented as clean Python modules under `AutoValue_v2/05_backend/`:

| File Path | Purpose & Responsibilities | Key Components |
| :--- | :--- | :--- |
| [`exceptions.py`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/exceptions.py) | Custom exception hierarchy for the pricing engine | `PricingEngineError`, `ModelNotFoundError`, `ModelIntegrityError`, `ModelLoadError`, `InvalidSpecificationError`, `PredictionError`, `InvalidPredictionOutputError` |
| [`schemas.py`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/schemas.py) | Pydantic v2 schemas for vehicle specifications and pricing outputs | `VehicleSpecification`, `PricingResponse`, `CATBOOST_PIPELINE_FEATURE_ORDER` |
| [`model_loader.py`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/model_loader.py) | Cryptographic verification, streaming hashing, and cached model deserialization | `load_catboost_model()`, `verify_model_hash()`, `compute_file_sha256()`, `clear_model_cache()` |
| [`pricing_service.py`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/pricing_service.py) | Core service orchestrator for single and batch base price prediction | `PricingService.predict_base_price()`, `PricingService.predict_batch()` |
| [`__init__.py`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/__init__.py) | Package initialization exposing public interface | Exports all public schemas, services, and exceptions |
| [`test_pricing_engine.py`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/test_pricing_engine.py) | Comprehensive 10-test verification suite | End-to-end verification of hashing, loading, schemas, latency, and governance |

---

## 3. Model Artifact Verification & Cryptographic Provenance

The model artifact was verified on disk prior to inference:

```
Artifact Location:  models/catboost_price_model.pkl
File Size:          2,947,865 bytes (2.81 MB)
Actual SHA-256:     0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f
Expected SHA-256:   0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f
Checksum Status:    100% MATCH (VERIFIED)
Pipeline Type:      sklearn.pipeline.Pipeline
Pipeline Steps:     ['preprocessor', 'regressor']
Preprocessor Type:  sklearn.compose.ColumnTransformer
Regressor Type:     catboost.core.CatBoostRegressor
```

---

## 4. Input & Output Schema Specification

### 4.1 Input Schema: `VehicleSpecification`
Enforces strict domain validation matching the CarDekho dataset modeling distribution:

```python
class VehicleSpecification(BaseModel):
    # Required Operational Attributes
    brand: str             # Normalized (.strip().title()), length [2, 50]
    model: str             # Normalized (.strip().title()), length [1, 100]
    vehicle_age: int       # Bound [0, 30] years
    km_driven: int         # Bound [100, 1,000,000] km
    seller_type: Literal["Dealer", "Individual", "Trustmark Dealer"]
    fuel_type: Literal["Diesel", "Petrol", "CNG", "LPG", "Electric"]
    transmission_type: Literal["Manual", "Automatic"]

    # Optional Technical Powertrain Attributes (Default: None)
    mileage: Optional[float] = None     # If provided: [1.0, 60.0] kmpl
    engine: Optional[float] = None      # If provided: [500.0, 8000.0] CC
    max_power: Optional[float] = None   # If provided: [15.0, 1000.0] bhp
    seats: Optional[float] = None       # If provided: [2.0, 14.0]
```

### 4.2 Output Schema: `PricingResponse`
Enforces immutability and strict zero-fabrication rules:

```python
class PricingResponse(BaseModel):
    predicted_base_price: float                                    # Price in INR via np.expm1()
    currency: Literal["INR"] = "INR"
    model_identifier: str = "catboost_price_model_v1_0191ad31"
    prediction_status: Literal["SUCCESS", "FAILED"] = "SUCCESS"
    confidence_interval_lower_bound: Optional[float] = None        # Strictly None
    confidence_interval_upper_bound: Optional[float] = None        # Strictly None
    confidence_interval_status: Literal["PENDING_EMPIRICAL_CALIBRATION"]
    features_used: dict[str, Any]                                  # Exact 11 values fed into model
    inference_time_ms: float                                       # Latency in ms
    log_prediction: float                                          # ln(1 + selling_price)
```

---

## 5. Feature Ordering & Missing-Value Imputation Verification

### 5.1 Exact Feature Ordering
The pipeline artifact specifies `feature_names_in_`. The `to_catboost_dataframe()` method strictly enforces this sequence:
1. `brand` (Categorical)
2. `model` (Categorical)
3. `vehicle_age` (Numerical)
4. `km_driven` (Numerical)
5. `seller_type` (Categorical)
6. `fuel_type` (Categorical)
7. `transmission_type` (Categorical)
8. `mileage` (Numerical)
9. `engine` (Numerical)
10. `max_power` (Numerical)
11. `seats` (Numerical)

### 5.2 Missing-Value Handling via Pipeline SimpleImputer
When secondary technical specifications (`mileage`, `engine`, `max_power`, `seats`) are omitted by the user, `VehicleSpecification` sets them to `None`.
The conversion method maps `None` to `np.nan`.
The pipeline's internal `preprocessor` (`ColumnTransformer`) contains:
- `Pipeline(steps=[('imputer', SimpleImputer(strategy='median'))])` on the numerical columns.
- `Pipeline(steps=[('imputer', SimpleImputer(strategy='most_frequent')), ('encoder', OneHotEncoder(handle_unknown='ignore'))])` on categorical columns.

This design completely avoids duplicating the preprocessing logic in custom backend code, allowing the authentic pre-trained imputer to handle missing values natively.

---

## 6. Live Test Execution Results

The verification script `AutoValue_v2/05_backend/test_pricing_engine.py` executed 10 comprehensive tests. All 10 passed:

```
================================================================================
      AUTOVALLUE V2 - PHASE 6A CORE PRICING ENGINE VERIFICATION SUITE       
================================================================================

[TEST 1] Verifying CatBoost model artifact existence and cryptographic hash...
  Artifact Path:   models/catboost_price_model.pkl
  Artifact Size:   2,947,865 bytes (2.81 MB)
  Calculated Hash: 0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f
  Expected Hash:   0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f
  -> TEST 1 PASSED: Cryptographic integrity 100% verified.

[TEST 2] Loading CatBoost pipeline via model_loader...
  Pipeline Steps:  ['preprocessor', 'regressor']
  Features In:     ['brand', 'model', 'vehicle_age', 'km_driven', 'seller_type', 'fuel_type', 'transmission_type', 'mileage', 'engine', 'max_power', 'seats']
  -> TEST 2 PASSED: Pipeline loaded and feature ordering confirmed.

[TEST 3] Testing error handling for missing and invalid model paths...
  Caught expected ModelNotFoundError: ModelNotFoundError
  Caught expected ModelIntegrityError: ModelIntegrityError
  -> TEST 3 PASSED: Model loading errors safely handled.

[TEST 4] Testing VehicleSpecification schema with complete and optional specifications...
  Full specification schema validation passed.
  Optional specifications omitted: correctly mapped to NaN for pipeline SimpleImputer.
  -> TEST 4 PASSED: Schema validation handles complete and missing optional specs.

[TEST 5] Testing fail-fast input validation on boundary and type violations...
  Caught expected ValidationError on missing brand.
  Caught expected ValidationError on vehicle_age > 30.
  Caught expected ValidationError on negative km_driven.
  Caught expected ValidationError on invalid fuel_type.
  Caught expected ValidationError on extra unknown fields.
  -> TEST 5 PASSED: Strict boundary and domain validation verified.

[TEST 6] Testing PricingService live prediction with full specification...
  Evaluated Vehicle:  Maruti Swift (5 yrs, 45,000 km)
  Predicted Price:    INR 469,292.63
  Log Prediction:     13.058984
  Model Identifier:   catboost_price_model_v1_0191ad31
  Currency:           INR
  Inference Latency:  71.01 ms
  Confidence Status:  PENDING_EMPIRICAL_CALIBRATION
  Lower Bound:        None
  Upper Bound:        None
  -> TEST 6 PASSED: Single prediction returns verified PricingResponse.

[TEST 7] Testing PricingService with missing optional specs (median imputation)...
  Evaluated Vehicle:  Hyundai I20 (no mileage, engine, power, seats)
  Predicted Price:    INR 862,089.36
  Features Fed:       {'brand': 'Hyundai', 'model': 'I20', 'vehicle_age': 3, 'km_driven': 25000, 'seller_type': 'Dealer', 'fuel_type': 'Diesel', 'transmission_type': 'Manual', 'mileage': nan, 'engine': nan, 'max_power': nan, 'seats': nan}
  -> TEST 7 PASSED: Pipeline SimpleImputer successfully handled NaN specs.

[TEST 8] Testing raw dictionary input and exception wrapping...
  Raw dict prediction succeeded: INR 813,914.67
  Caught expected InvalidSpecificationError on incomplete dict: InvalidSpecificationError
  -> TEST 8 PASSED: Dictionary inputs validated and wrapped cleanly.

[TEST 9] Testing high-throughput batch prediction...
  Car 1 (Maruti Alto): INR 247,120.21 | Latency: 2.46 ms
  Car 2 (Hyundai Creta): INR 1,212,039.53 | Latency: 2.46 ms
  Car 3 (Toyota Innova): INR 899,325.79 | Latency: 2.46 ms
  Car 4 (Toyota Fortuner): INR 2,721,982.72 | Latency: 2.46 ms
  Car 5 (BMW 3 Series): INR 2,721,141.70 | Latency: 2.46 ms
  -> TEST 9 PASSED: Batch prediction executed successfully.

[TEST 10] Checking strict governance invariants...
  -> TEST 10 PASSED: All governance invariants strictly satisfied.

================================================================================
       ALL 10 VERIFICATION TESTS PASSED SUCCESSFULLY WITH ZERO ERRORS        
================================================================================
```

---

## 7. Known Limitations & Technical Governance Adherence

1. **Intact Market Baseline Only:** The pricing engine strictly evaluates baseline pre-owned vehicle value in undamaged condition. It does not apply defect discounts, workshop repair deductions, or condition penalties.
2. **Confidence Intervals Pending Calibration:** As established in Phase 4.1, model RMSE ($₹ 164,129.73$) was calculated in INR space. In accordance with strict governance, confidence bounds are returned as `None` with status `PENDING_EMPIRICAL_CALIBRATION`. No artificial or uncalibrated intervals are emitted.
3. **Out-of-Vocabulary Categories:** Unseen car brands or models are handled gracefully by CatBoost's one-hot encoder via `handle_unknown='ignore'`. However, valuations for unknown exotic models will rely predominantly on the powertrain and odometer attributes.

---

## 8. Gate 6A Verification & Handover

- [x] All 5 required backend modules implemented under `AutoValue_v2/05_backend/`.
- [x] Authenticity of `models/catboost_price_model.pkl` cryptographically verified (SHA-256 `0191ad31...`).
- [x] Exact 11-feature sequence and data types enforced.
- [x] Missing optional numeric specs successfully handled via pipeline `SimpleImputer(strategy='median')`.
- [x] All 10 verification tests executed and passed with zero errors.
- [x] Confidence intervals remain `None` with `PENDING_EMPIRICAL_CALIBRATION`.
- [x] Zero backend code or models modified outside of Phase 6A scope.

Phase 6A is complete. We await user review and approval before proceeding to **Phase 6B: Core Pricing Engine Automated Testing Suite**.
