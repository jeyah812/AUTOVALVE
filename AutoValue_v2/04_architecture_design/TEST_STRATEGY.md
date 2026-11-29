# AutoValue v2 — Comprehensive Test Strategy & Verification Plan

## 1. Testing Philosophy & Quality Objectives

The AutoValue v2 test suite verifies the modular monolithic Python application (`autovalue`) across unit, boundary, invariant, and integration levels.

### Core Testing Invariants:
1. **100% In-Process Execution:** Tests execute in-process within a standard Python environment with zero inter-process network overhead.
2. **100% Offline Capability:** All core tests execute without external internet access, API keys, or GPU hardware.
3. **Deterministic Governance Validation:** The Zero-Fabrication Mandate, Human Review State Machine, and Invariant Checks are verified under all boundary conditions.
4. **Execution Speed:** Complete test suite execution must take under 10 seconds on local CPU.

---

## 2. Test Pyramid for Modular Monolith

```
                             / \
                            /   \
                           / E2E \       Tier 4: Live Demonstration & Colab Verification
                          / Appr. \      (Full Gradio UI + Colab GPU live inference)
                         /---------\
                        / Integration\   Tier 3: In-Process Service Integration Tests
                       /   Flows      \  (AppraisalService Orchestrator + Multi-Tier Dataflow)
                      /-----------------\
                     /     Contract      \ Tier 2: Pydantic Schema & Boundary Tests
                    /  & Invariant Checks \ (100% Coverage of Feature & Domain Bounds)
                   /-----------------------\
                  /        Unit Tests       \ Tier 1: Service Class Logic & Model Tests
                 / (Mocked YOLO, CatBoost)   \ (Deterministic Algorithms, Catalog Lookups)
                +-----------------------------+
```

---

## 3. Mocking Strategy: Local CPU vs Google Colab GPU

| Component | Local CPU Runtime Strategy | Google Colab GPU Runtime Strategy |
| :--- | :--- | :--- |
| **CatBoost Pricing Pipeline** | Live CPU inference ($10.26$ ms latency) | Live CPU inference on Colab runtime |
| **YOLO11s CarDD Perception** | `MockDamagePerceptionService` (returns deterministic synthetic detections or cached Phase 3 detections) | Live Ultralytics YOLO11s CUDA inference on Tesla T4 GPU ($< 25$ ms/img) |
| **Sightengine Authenticity** | `MockSightengineClient` (simulated score) | Live API call (if credentials present) or skipped advisory check |
| **Gemini Explanation** | `MockGeminiClient` (template fallback verification) | Live Gemini Flash API or deterministic template fallback |

---

## 4. The 14 Mandatory Test Cases (Corrected)

### Scenario 1: Standard Multimodal Happy Path (Maruti Swift 2018)
- **Inputs:** Valid 11 specs for 2018 Maruti Swift VXI, 2 images with 1 scratch and 1 dent.
- **Review:** Appraiser explicitly confirms both defects as `minor`.
- **Expected Outcome:**
  * Tier 1 Base Price $\approx$ ₹ 5,50,000.
  * Tier 2 confirms 2 defects.
  * Tier 3 queries catalog: Scratch minor (₹ 800 - ₹ 2,000) + Dent minor (₹ 1,200 - ₹ 2,200) = Total ₹ 2,000 - ₹ 4,200.
  * Indicative Adjusted Range: ₹ 5,45,800 to ₹ 5,48,000.
  * Governance passes with 100% compliance.

### Scenario 2: Missing Optional Specifications (Median Imputation)
- **Inputs:** Specification payload with `mileage = None` and `engine = None`.
- **Expected Outcome:**
  * `VehicleSpecification` accepts `None` without validation error.
  * `to_catboost_df()` converts `None` to `np.nan`.
  * Trained pipeline's internal `preprocessor` executes `SimpleImputer(strategy='median')` natively.
  * Valid base price emitted without failure.

### Scenario 3: Extreme Luxury Vehicle Out-of-Distribution (Porsche Cayenne)
- **Inputs:** Vehicle age 3, km 15,000, engine 3996 CC, max_power 550 bhp, seats 5, brand Porsche, model Cayenne.
- **Expected Outcome:** Pipeline executes valid inference without integer overflow. Bounds validator accepts luxury values. Output price accurately reflects segment.

### Scenario 4: High Mileage Stress Test (500,000 km)
- **Inputs:** 2012 Toyota Innova with `km_driven = 500,000`.
- **Expected Outcome:** Base price prediction accounts for heavy odometer depreciation while remaining strictly positive ($> 0$).

### Scenario 5: Unknown Vehicle Brand (Tesla Model 3 / Genesis)
- **Inputs:** Brand "Tesla", Model "Model 3" (unseen in CarDekho training vocabulary).
- **Expected Outcome:** CatBoost handles unseen categorical level gracefully via native one-hot encoder handling (`handle_unknown='ignore'`); predicts realistic baseline based on numeric attributes.

### Scenario 6: Zero Detections Logged by YOLO (Clean Vehicle Confirmation)
- **Inputs:** Valid vehicle specs, 3 images of clean car. YOLO returns zero bounding boxes above $\tau = 0.25$.
- **Review:** Appraiser visually inspects views and explicitly confirms no defects (`NO_DEFECTS_CONFIRMED`).
- **Expected Outcome:**
  * Perception status: `ZERO_DETECTIONS_LOGGED`.
  * Repair estimate status: `No defects confirmed`. Total repair = ₹ 0.
  * Adjusted price equals Tier 1 base price: $P_{\text{adjusted}} = P_{\text{base}}$.

### Scenario 7: All YOLO Candidate Detections Rejected by Appraiser
- **Inputs:** YOLO detects 2 candidate scratches (reflections/dust). Candidates initialized as `PENDING_REVIEW`.
- **Review:** Appraiser audits both candidate boxes and explicitly marks both `REJECTED` with audit reason "Surface reflection".
- **Expected Outcome:**
  * Demonstrates that unreviewed candidates do not auto-reject.
  * Tier 2 reports `raw_detections = 2`, `rejected_detections = 2`, `confirmed_defects = 0`.
  * Tier 3 repair cost = ₹ 0. Adjusted price equals intact base price.

### Scenario 8: Partial Confirmation and Modification
- **Inputs:** YOLO detects 1 dent (classified moderate, conf 0.82) and 1 scratch (conf 0.35).
- **Review:** Appraiser confirms dent as `severe` (crease detected) and rejects scratch as dirt mark.
- **Expected Outcome:** Only 1 defect propagates to Tier 3 with severity `severe`. Catalog lookup applies severe dent rates.

### Scenario 9: Pure Manual Defect Logging (No Computer Vision)
- **Inputs:** User uploads no images or perception is disabled. Appraiser observes broken taillamp and manually logs `lamp_broken` (moderate).
- **Expected Outcome:** Tier 2 records defect with `source = 'human_manual_entry'`. Tier 3 prices the manual defect via catalog. Valuation is successfully adjusted.

### Scenario 10: Zero-Fabrication Mandate Enforcement (Unmapped / Missing Combination)
- **Inputs:** Appraiser enters or confirms an unpopulated defect combination (e.g. `glass_shatter:minor`, which is one of the 3 unpopulated combinations in `workshop_repair_catalog.json`).
- **Expected Outcome:**
  * `RepairEstimationService` finds no entry in catalog.
  * Zero-Fabrication Mandate triggers immediately: `status = "Repair estimate unavailable"`.
  * `total_repair_min = None`, `total_repair_max = None`.
  * `min_adjusted_price = None`, `max_adjusted_price = None`.
  * Base price remains completely intact. **Zero price fabrication.**

### Scenario 11: Corrupted or Unreadable Image Ingestion
- **Inputs:** One valid JPEG and one corrupted file (truncated bytes).
- **Expected Outcome:** `ImageProcessingService` traps `InvalidImageError` for corrupt file, logs warning, and continues processing the valid JPEG. Appraisal is not aborted.

### Scenario 12: Gemini API Key Missing or Service Outage
- **Inputs:** `GEMINI_API_KEY` is unset or API returns HTTP 429/503.
- **Expected Outcome:** `GeminiExplanationService` generates an auditable markdown template containing all factual numbers. Core appraisal uptime remains 100%.

### Scenario 13: Multi-View Duplicate Image Upload
- **Inputs:** User uploads identical car photo for front and side-left views.
- **Expected Outcome:** `ImageProcessingService` flags identical SHA-256 and dHash match, logs duplicate flag, and prevents duplicate processing.

### Scenario 14: End-to-End Modular Monolith Orchestration
- **Inputs:** Complete workflow from spec entry, image ingestion, simulated perception, human review, repair estimation, governance audit, and narrative generation.
- **Expected Outcome:** Fully populated `FinalAppraisalReport` emitted in-process, governance compliance verified, and audit trail complete.

---

## 5. Confidence Interval Verification Protocol

- **Test Specification:** Unit test asserts that for any `BasePricePrediction`:
  * `confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"`
  * `lower_bound_inr is None`
  * `upper_bound_inr is None`
- **Rationale:** Prevents regression into unsupported formulas that confound log and INR metrics.
