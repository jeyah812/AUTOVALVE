# Test Execution Report — Phase 9 Backend Validation Suite

**Execution Command:** `python -m pytest AutoValue_v2/05_backend/tests -v --tb=short`  
**Total Collected & Executed:** **274** pytest items  
**Passed:** **274** (`100%`)  
**Failed:** **0**  
**Skipped:** **0**  
**Warnings:** **1** (`PytestRemovedIn10Warning` from external `anyio` plugin)  
**Duration:** `28.07s`  
**Raw Log:** [pytest_results.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/pytest_results.txt)  
**Full Matrix CSV (274 rows):** [test_case_matrix.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/test_case_matrix.csv)

---

## 1. Suite Composition (Preserved + New)

- **Existing Phase 6–8 Baseline Preserved Unmodified:** `213` passed across 9 existing test files (`test_damage_perception.py`, `test_fastapi_endpoints.py`, `test_human_review_governance.py`, `test_json_serialization.py`, `test_model_loader.py`, `test_numerical_consistency.py`, `test_phase8_services.py`, `test_pricing_service.py`, `test_regression_benchmark.py`, `test_schemas.py`).
- **New Phase 9 Validation Suite ([test_phase9_validation_suite.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/tests/test_phase9_validation_suite.py)):** `61` passed pytest items (`59` test functions, including parametrized `JPEG`/`PNG`/`WEBP` format verification).

---

## 2. Category Breakdown (`test_phase9_validation_suite.py`)

| Category | Executed Items | Key Scenarios Verified | Outcome |
| :--- | :---: | :--- | :---: |
| **1. Health, Metadata & Evidence Endpoints** | 5 | Authentic CarDD `/api/health`, `gemini_configured` without secret leak, 32/120 vocab, evidence payload, path traversal (`400`/`404`) | **5 passed** |
| **2. CatBoost Pricing & Input Validation** | 8 | Age (`0..30`) and km (`100..1M`) boundaries, `extra="forbid"`, case-insensitive normalization, NaN median imputation vs explicit specs, OOV Tesla Model 3 warning, `expm1(log_prediction)` tolerance | **8 passed** |
| **3. Authentic YOLO Checkpoint & Inference** | 6 | SHA-256 `dacbca41...` load on CPU, exact 6 CarDD classes, rejection of `models/best.pt` and `models/yolo11s.pt`, missing file & invalid device (`tpu`), taxonomy mismatch, live inference on `sample_car_view1.jpg`, conf `< 0.25` error | **6 passed** |
| **4. Image Validation, Types & Upload Limits** | 8 | Valid JPEG/PNG/WebP (`3` parametrized), extension/MIME spoofing, empty/corrupt payloads, oversize upload limit, `views_json` length mismatch & invalid `VehicleView` (`422`) | **8 passed** |
| **5. Human Review Decisions** | 6 | `CONFIRMED` with severity, `MODIFIED` class/severity, invalid empty `MODIFIED`, `REJECTED` requires audit reason & transitions `ALL_DEFECTS_REJECTED`, unknown ID (`404`) & duplicate ID (`422`), partial progression (`REVIEW_IN_PROGRESS`) | **6 passed** |
| **6. Manual Defect Entry** | 5 | `PERCEPTION_UNAVAILABLE` manual entry, `NO_IMAGES_PROVIDED` manual entry, `detection_reference` forbidden on manual entry, undamaged confirmation conflicts (`409`/`422`), manual defect supersedes undamaged | **5 passed** |
| **7. Governance & Custody Verification** | 6 | Premature finalize (`409`), finalize with request body rejected (`422`), `model_copy()` & reconstructed `HumanReviewResult` rejected, stale revision replay rejected, external `detection_batch` rejected, `PERCEPTION_UNAVAILABLE` requires explicit review | **6 passed** |
| **8. Price Invariance & Strict Repair Policy** | 5 | Unverified costs isolated (`applied_to_valuation=False`, `min_adjusted_price_inr=None`), missing catalog `glass_shatter:minor`, inspected undamaged `0.0` deduction, `NO_IMAGES_PROVIDED` -> `Skipped`, tampered price invariance failure | **5 passed** |
| **9. Gemini Configured & Fallback Behavior** | 5 | Missing API key fallback, exception secret `[REDACTED]` fallback, empty response fallback, `404` retry to `gemini-1.5-flash`, live client cannot alter base price or repair totals | **5 passed** |
| **10. Complete End-to-End Appraisal Workflows** | 7 | Authentic CarDD CPU image e2e, zero-image valid vehicle e2e, `PERCEPTION_UNAVAILABLE` manual defect e2e, `MODIFIED -> REJECTED -> ALL_DEFECTS_REJECTED` e2e, duplicate SHA-256 image warning e2e, OOV Tesla e2e, zero YOLO detections + manual defect + live Gemini mock e2e | **7 passed** |

---

## 3. Initial Failure Encountered & Fixed Within Phase 9 Test Authoring

During initial execution of the new `test_phase9_validation_suite.py`, `test_cat2_expm1_log_prediction_consistency` failed because it compared `math.expm1(13.277009) = 583621.1214` against `predicted_base_price = 583621.01` with a naive `1e-4` absolute tolerance, ignoring rounding of `log_prediction` to 6 decimals. Updated the test assertion to invoke the frozen `verify_pricing_log_consistency(predicted_base_price, log_prediction)` tolerance helper (`tol ≈ ₹ 0.30`). All `274` tests then passed cleanly with zero failures and zero skips.
