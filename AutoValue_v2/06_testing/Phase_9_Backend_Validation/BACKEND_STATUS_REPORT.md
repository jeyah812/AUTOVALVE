# Backend Status Report — Phase 9 Validation

**Overall Status:** **OPERATIONAL** (Local FastAPI + Verified CatBoost + Authentic CarDD CPU YOLO11s + Strict Custody Governance + Deterministic Gemini Fallback)  
**Frozen Phase 0–8 Code Status:** **UNMODIFIED** (only additive Phase 9 test suite added in `AutoValue_v2/05_backend/tests/test_phase9_validation_suite.py`; `.env` created locally from `.env.example`)

---

## 1. Component Verification Matrix

| Component | Module / Artifact | Observed State | Evidence |
| :--- | :--- | :--- | :--- |
| **FastAPI Startup** | `api_app.py` | Operational (`uvicorn api_app:app --host 127.0.0.1 --port 8011`) | [backend_startup.log](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/logs/backend_startup.log) |
| **CatBoost Model** | `models/catboost_price_model.pkl` | Loaded & verified (`SHA-256: 0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`) | [api_smoke_results.json](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/api_smoke_results.json) |
| **CarDD Checkpoint** | `models/cardd_best.pt` | Loaded on CPU (`SHA-256: dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`) | [environment_report.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/environment/environment_report.txt) |
| **COCO Safeguard** | `models/best.pt`, `models/yolo11s.pt` | Strictly rejected (`SHA-256: 85a76fe8...`) via `CheckpointIntegrityError` | [test_phase9_validation_suite.py](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/tests/test_phase9_validation_suite.py) |
| **YOLO Adapter** | `yolo_inference_adapter.py` | Six CarDD classes enforced (`dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`) | [inference_log.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/logs/inference_log.txt) |
| **Image Validation** | `image_validation.py` | Enforces JPEG/PNG/WebP, extension/MIME parity, `<= 15 MiB`, SHA-256 provenance | `274/274` pytest pass |
| **Human Review & Governance** | `human_review_service.py`, `governance_service.py` | Detections start `PENDING_REVIEW`; premature finalize returns HTTP `409`; client body returns HTTP `422` | [api_smoke_results.json](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/api_smoke_results.json) |
| **Appraisal & Repair Policy** | `appraisal_service.py`, `repair_service.py` | Strict Zero-Fabrication mode; `Repair estimate unavailable` keeps adjusted valuation `None` | [api_smoke_results.json](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/api_smoke_results.json) |
| **Gemini Service** | `gemini_service.py` | `GEMINI_API_KEY` loaded server-side; HTTP `404` on live model call safely falls back to `FALLBACK_TEMPLATE` without secret leakage | [api_smoke_results.json](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/api_smoke_results.json) |

---

## 2. Live API Smoke Workflow Observed (`api_smoke_results.json`)

Running a real end-to-end HTTP session from `AutoValue_v2/05_backend`:
1. `GET /api/health` -> HTTP `200`: `catboost_loaded=true`, `perception_configured=true`, `gemini_configured=true`, `cardd_model_identifier="cardd-yolo11s:sha256:dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca"`.
2. `GET /api/metadata` -> HTTP `200`: `32` trained brands, `120` trained models, `6` CarDD classes, `3` severities, `7` vehicle views.
3. `GET /api/model-lab/evidence` -> HTTP `200`: `7` pricing leaderboard entries, `9` example images, `test_374_map50=0.75`.
4. `POST /api/appraisals/sessions` (Maruti Swift + `sample_car_view1.jpg`) -> HTTP `201`:
   - `tier1_base_price_inr`: `583621.01`
   - `perception_available`: `true`
   - `initial_assessment_state`: `"DEFECTS_AWAITING_REVIEW"` (`1` candidate detection)
5. Premature `POST /finalize` -> HTTP `409 Conflict` (`"Cannot finalize appraisal while candidate detections remain pending review."`).
6. `POST /review` (confirming detection as `minor`) -> HTTP `200`: `review_status="REVIEW_COMPLETED"`.
7. `POST /finalize` -> HTTP `200`: `final_assessment_state="DEFECTS_CONFIRMED"`, `tier3_repair_status="Repair estimate unavailable"`, `min_adjusted_price_inr=null`, `governance_compliant=true`.

---

## 3. Observed Caveat & Minimal Proposed Fix (Gemini Live Endpoint)

During the live HTTP smoke test, `.env` had `GEMINI_API_KEY` configured with `GEMINI_MODEL_ID=gemini-2.0-flash`. When `GeminiExplanationService` called the remote Gemini API (`google-genai 3.6.1`), the initial call failed and retried `gemini-1.5-flash`, which returned:
`404 NOT_FOUND: models/gemini-1.5-flash is not found for API version v1, or is not supported for generateContent.`

The deterministic fallback preserved the finalized report (`FALLBACK_TEMPLATE`) without erroring or exposing any secret.

**Smallest Proposed Change (not applied silently):**
- Update `GEMINI_MODEL_ID` in local `.env` to a currently supported model available to the API key (e.g., `gemini-2.5-flash`) and/or update the 404 fallback model constant in `AutoValue_v2/05_backend/gemini_service.py` line 214–215 from `"gemini-1.5-flash"` to `"gemini-2.5-flash"`.
