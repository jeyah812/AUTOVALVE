# Phase 11.3 — Mandatory Preflight Report (`PREFLIGHT_REPORT.md`)

**Timestamp:** `2026-11-29`  
**Workspace:** `C:\Users\Harshini Darshan\OneDrive\Desktop\auto\AutoValue_v2`

---

## 1. Phase 11.2 Prior Evidence Inspected
Read cleanly prior to execution:
- [phase_11_2/FIXES_APPLIED.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_2/FIXES_APPLIED.md)
- [phase_11_2/TEST_RESULTS.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_2/TEST_RESULTS.md) (`408 passed, 0 failed, 0 skipped`, frontend `vite build` exit `0`)
- [phase_11_2/DEPENDENCY_AUDIT.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_2/DEPENDENCY_AUDIT.md)
- [phase_11_2/CONCURRENCY_TESTS.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_2/CONCURRENCY_TESTS.md)

---

## 2. Git & Secrets Preflight
- **Branch / Latest Commit:** `main` at `dceaf73 Initial commit`.
- **Working Tree State (Uncommitted & Unpushed Local State):**
  - Modified tracked files (`9`): `.env.example`, `AutoValue_v2/05_backend/README.md`, `ai_only_gemini_service.py`, `ai_only_schemas.py`, `ai_only_service.py`, `ai_only_valuation.py`, `api_app.py`, `appraisal_service.py`, `human_review_service.py`.
  - Untracked additions (`4` paths): `AutoValue_v2/05_backend/requirements.txt`, `AutoValue_v2/05_backend/tests/test_backend_hardening_audit.py`, `AutoValue_v2/08_backend_hardening/`, `AutoValue_v2/09_integration_verification/`.
- **Staged Index:** Clean / empty (`0` files staged).
- **Secret Handling:** `.env` exists locally (keys detected: `GEMINI_API_KEY`, `GEMINI_MODEL_ID`, `AUTOVALUE_ALLOWED_ORIGINS`, `AUTOVALUE_CARDD_CHECKPOINT_PATH`, `AUTOVALUE_CARDD_DEVICE`), remains untracked/gitignored, and zero secret values were read or logged.

---

## 3. Model Artifacts & Image Corpus Preflight
- **CatBoost (`models/catboost_price_model.pkl`):** Present; verified SHA-256 `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f` (**EXACT MATCH**).
- **CarDD YOLO11s (`models/cardd_best.pt`):** Present; verified SHA-256 `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca` (**EXACT MATCH**).
- **Rejected COCO Weights (`models/best.pt`, `models/yolo11s.pt`):** Present cleanly and unconfigured.
- **Local Test Images:** `3` sample images in `sample_images/` (`sample_car_view1.jpg`–`view3.jpg`) and `6` CarDD damage examples in `AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/`.
- **Initial Port Status:** Ports `8000` and `5173` free prior to startup.
- **Preflight Status:** **PASS** (ready to execute clean environment and live integration checks).
