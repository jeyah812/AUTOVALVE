# AutoValue India — Final Comprehensive Validation Report

**Date:** 2026-11-29  
**Workflow Added:** Isolated `AI_ONLY_DEMO` (`AI_ESTIMATED_PROVISIONAL` pricing adjustment)  
**Legacy Governed Workflow Status:** Completely intact and untouched (`409 Conflict` gate preserved)

---

## 1. Gemini Model Actually Used
- **Configured Model in `.env`:** `GEMINI_MODEL_ID=gemini-3.8-flash`
- **Actual Live Runtime Observation:** During all live runs on 2026-11-29, `gemini-3.8-flash` intermittently returned `503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED` ("This model is currently experiencing high demand"). `AiOnlyGeminiService` automatically failed over cleanly to **`gemini-3.5-flash-lite`** and **`gemini-3.6-flash`**, recording `requested_model="gemini-3.8-flash"`, the exact `model_used` served, and an explicit fallback notice in every API payload and evidence JSON.

## 2. Real Gemini API Connection Result
- **`LIVE-GEMINI-CONN-01` ([model_connection_test.json](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/gemini/model_connection_test.json)):** `api_status: "GEMINI_LIVE"`, `parsed_response: {"ok": true}`, `requested_model: "gemini-3.8-flash"`, `model_used: "gemini-3.5-flash-lite"`.

## 3. Number of Test Cases Executed
- **386 total pytest items executed** (`274` existing baseline tests + `112` new Phase 10 tests in [test_ai_only_comprehensive_suite.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/tests/test_ai_only_comprehensive_suite.py)).
- Breakdown of the `112` new suite tests across the 7 planned categories:
  1. Gemini connection & model tests: `6`
  2. CatBoost pricing tests: `12` (`8` methods including `5` parametrized Indian vehicle archetypes)
  3. YOLO detection & checkpoint tests: `22` (`17` methods including `6` parametrized CarDD class checks)
  4. Gemini damage assessment tests: `22` (`16` methods including `7` parametrized defect severity checks)
  5. Repair cost & adjusted valuation tests: `16`
  6. End-to-end AI-only appraisal tests: `22` (`16` methods including `7` parametrized defect archetypes)
  7. Error handling, security & governance isolation tests: `12`

## 4. Passed, Failed and Skipped Counts
- **Passed:** `386`
- **Failed:** `0`
- **Skipped:** `0`
- **Warnings:** `1` (pre-existing `PytestRemovedIn10Warning` from external `anyio` pytest plugin)
- Raw log: [pytest_results.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/test_results/pytest_results.txt) | Matrix: [TEST_CASE_MATRIX.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/TEST_CASE_MATRIX.csv)

## 5. Number of Real Gemini API Requests
- **`17` live network Gemini request sequences executed cleanly across end-to-end validation** (`1` connection check + `16` live FastAPI narrative/multimodal assessment calls across `E2E-01`..`E2E-06`; zero-image scenarios `E2E-03` & `E2E-05` intentionally skipped multimodal damage assessment rather than inventing defects).

## 6. Number of Real YOLO Image Inferences
- **`11` direct CPU inferences via `UltralyticsYoloAdapter("models/cardd_best.pt", device="cpu")`** logged in [inference_metrics.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/yolo/inference_metrics.csv) (plus additional live HTTP session inferences during `E2E-01`, `E2E-02`, `E2E-04`, `E2E-06`, and pytest CPU suite runs).
- Cold-start warmup latency: `4244.04 ms` (`sample_car_view1.jpg`); steady-state CPU latency across images 2–11: `106.07–165.23 ms`.

## 7. Number of Authentic CarDD Images Evaluated
- **`9` unique local vehicle images** (`3` unannotated sample car views + `6` pre-annotated `YOLO_PREDICTION_EXAMPLES` validation images) plus **`2` real degraded image conditions** (blurred & darkened `sample_car_view1.jpg`) = **`11` local images evaluated** ([predictions.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/yolo/predictions.csv)).
- **Missing 50-Image Dataset Scope Disclosure:** The full 4,000-image CarDD `test2017` archive (`374` test images with `instances_test2017.json`) resides on Google Drive and is not present locally. No local ground-truth JSON annotations exist, so **no P/R/F1/mAP metrics were claimed or computed for this local run**.

## 8. GPU/CPU Used
- **CPU (`torch 2.15.0+cpu`, `cuda_available = False`)** on Windows 10 AMD64. Google Colab T4 was not connected in this local session; historical/Phase 7A Colab T4 results remain separately preserved.

## 9. CatBoost Prediction Validation
- SHA-256 verified (`0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`), `expm1(log_prediction)` consistency verified, bounds enforced, OOV warnings triggered for unseen models (`Tesla Model 3` -> `is_oov=True`, `₹9,75,921.33`). Observed live predictions recorded in [base_price_predictions.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/pricing/base_price_predictions.csv).

## 10. Adjusted Valuation Validation
- Verified `total_ai_estimated_deduction = sum(unique validated suggested_deductions)` and `provisional_adjusted_value = max(0, predicted_base_price - total_ai_estimated_deduction)` with explicit `AI_ESTIMATED_PROVISIONAL` status and `workshop_catalog_status = "SEPARATE_UNVERIFIED_CATALOG_NOT_USED"`.
- In live scenario `E2E-06-Damaged-CarddVal1193` ([adjusted_valuations.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/07_comprehensive_validation/pricing/adjusted_valuations.csv)):
  - Base Price (`Hyundai i20`): `₹6,97,804.73`
  - Live Gemini (`gemini-3.5-flash-lite`) assessed `scratch` (`moderate`, `₹2,500–₹6,000`, deduction `₹4,000`) and `dent` (`severe`, `₹5,000–₹12,000`, deduction `₹8,000`)
  - Total Deduction: `₹12,000.00`
  - Provisional Adjusted Value: **`₹6,85,804.73`**

## 11. End-to-End Scenario Results
All `6` live HTTP `POST /api/ai-demo/appraisals` scenarios returned HTTP `201`:
- `E2E-01-Maruti-Swift-Sample1`: Base `₹5,83,621.01`, low-conf YOLO dent `0.27` flagged visually uncertain by Gemini -> deduction `₹0.00`, Adjusted `₹5,83,621.01` (`GEMINI_LIVE`).
- `E2E-02-Hyundai-Creta-CleanView3`: Base `₹10,75,017.52`, `0` detections -> Adjusted `₹10,75,017.52` (`GEMINI_LIVE`).
- `E2E-03-Toyota-Fortuner-NoImages`: Base `₹9,24,195.27`, no images -> damage assessment skipped honestly (`FALLBACK_DETERMINISTIC`), final narrative `GEMINI_LIVE`, Adjusted `₹9,24,195.27`.
- `E2E-04-Maruti-MultiAngle-1and2`: Base `₹7,41,841.13`, `2` low-conf YOLO candidates flagged uncertain reflections by Gemini -> deduction `₹0.00`, Adjusted `₹7,41,841.13` (`GEMINI_LIVE`).
- `E2E-05-Tesla-OOV-NoImages`: Base `₹9,75,921.33`, OOV advisory preserved -> Adjusted `₹9,75,921.33` (`GEMINI_LIVE`).
- `E2E-06-Damaged-CarddVal1193`: Base `₹6,97,804.73`, `2` defects (`scratch` + `dent`) -> Deduction `₹12,000.00`, Adjusted `₹6,85,804.73` (`GEMINI_LIVE`).

## 12. Regression Test Results
- Baseline prior to this work: `274 passed, 0 failed, 0 skipped`.
- Current full backend run: **`386 passed, 0 failed, 0 skipped`** (all `274` prior tests preserved cleanly with zero weakened assertions; frontend `npx tsc --noEmit && vite build` also passed with `0` errors).

## 13. Files Changed / Added
- **Environment:** [.env](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/.env) (`GEMINI_MODEL_ID=gemini-3.8-flash`)
- **Backend (New Isolated Modules + Additive API Routes + Non-Breaking Gemini Model List Update):**
  - [ai_only_schemas.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_schemas.py)
  - [ai_only_valuation.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_valuation.py)
  - [ai_only_gemini_service.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_gemini_service.py)
  - [ai_only_service.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_service.py)
  - [api_app.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/api_app.py) (additive `/api/ai-demo/appraisals*` endpoints + health fields)
  - [gemini_service.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/gemini_service.py) (`DEFAULT_CANDIDATE_MODELS` updated cleanly + `25s` timeout on live client)
  - [test_ai_only_comprehensive_suite.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/tests/test_ai_only_comprehensive_suite.py) (`112` new tests)
- **Frontend (`AutoValue_v2/06_frontend/src/`):**
  - [config.ts](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/api/config.ts), [types.ts](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/api/types.ts), [client.ts](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/api/client.ts)
  - [AiDemoReportStep.tsx](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/components/appraisal/AiDemoReportStep.tsx), [AiDemoAppraisalPage.tsx](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/pages/AiDemoAppraisalPage.tsx)
  - [Layout.tsx](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/components/Layout.tsx), [DashboardPage.tsx](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/pages/DashboardPage.tsx), [LandingPage.tsx](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/pages/LandingPage.tsx), [App.tsx](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/App.tsx)

## 14. Known Limitations
1. **`gemini-3.8-flash` Transient Load:** Upstream Gemini API experienced intermittent `503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED` spikes on `gemini-3.8-flash`, so live responses in this session were served via resilient failover to `gemini-3.6-flash` / `gemini-3.5-flash-lite`.
2. **Local Dataset & Hardware Scope:** Only `9` unique local vehicle JPGs (`+2` degraded variants) were available locally without ground-truth bounding boxes, and inference ran on CPU without Google Colab T4 GPU access.
3. **In-Memory Session Scope & Live Chrome Check:** Appraisal sessions stay in process memory, and interactive Chrome DevTools browser automation was not executed here because host Chrome remote debugging (`DevToolsActivePort`) was inactive (API + Vite `tsc`/`vite build` were directly verified).

## 15. Exact Evidence Folder Location
`C:\Users\Harshini Darshan\OneDrive\Desktop\auto\AutoValue_v2\07_comprehensive_validation`
