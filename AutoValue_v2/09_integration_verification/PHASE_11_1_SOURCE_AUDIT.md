# Phase 11.1 — AutoValue v2 Read-Only Source Code & Integration Audit

**Audit Type:** Strict Read-Only Verification (`git` state, backend source vs `FIXES_APPLIED.md`, test evidence correspondence, integrity, security, and artifact readiness)  
**Date:** 2026-11-29  
**Audit Baseline Claims Verified Against:** `403 passed, 0 failed, 0 skipped` backend tests (`AutoValue_v2/08_backend_hardening/`), frontend production build pass, intact frozen model weights.  
**Repository State Impact:** Zero existing source files, test files, model weights, or `.env` files were modified or staged.

---

## 1. Git Synchronization Status — `WARNING`

| Check | Observed Value | Status |
|---|---|---|
| Current Branch | `main` | `VERIFIED` |
| Remote Origin | `https://github.com/jeyah812/AUTOVALVE.git` (fetch & push) | `VERIFIED` |
| Latest Commit | `dceaf73 Initial commit` | `VERIFIED` |
| Tracking Sync | `Your branch is up to date with 'origin/main'.` | `VERIFIED` |
| Staged Index (`git diff --cached`) | Empty (`0` staged changes) | `VERIFIED` |
| Unstaged Modified Tracked Files (`git diff --stat`) | **7 files (`+406 / -133` lines):** `.env.example`, `AutoValue_v2/05_backend/README.md`, `ai_only_gemini_service.py`, `ai_only_schemas.py`, `ai_only_service.py`, `ai_only_valuation.py`, `api_app.py` | `WARNING` |
| Untracked Phase 10 Additions | `AutoValue_v2/05_backend/tests/test_backend_hardening_audit.py`, `AutoValue_v2/08_backend_hardening/` (excluded `.env` & gitignored binaries) | `WARNING` |
| Pushed to GitHub (`origin/main`) | **No** — Phase 10 hardening edits & test suite are local-only working tree changes and are **not committed or pushed**. | `WARNING` |

---

## 2. Files Inspected

### Source & Configuration Files
- [api_app.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/api_app.py) (`_resolve_checkpoint_path`, `_build_optional_damage_service`, `_read_upload_bounded`, `_parse_and_ingest_uploads`, `create_app`, CORS, exception handlers, endpoints)
- [ai_only_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_service.py) (`AiOnlyAppraisalService`, `_lock`, `run_appraisal`, `get_report`, `get_uploaded_image`)
- [ai_only_gemini_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_gemini_service.py) (`MAX_GEMINI_IMAGES_PER_CALL`, `_build_fallback_assessments`, `_parse_and_validate_assessments`, `_assess_chunk`, `assess_damage`, `generate_preliminary_explanation`, `generate_final_explanation`)
- [ai_only_schemas.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_schemas.py) (`AiDamageAssessmentItem`, `AiDamageAssessmentBatch`, `AiProvisionalValuation`, `AiOnlyAppraisalReport`)
- [ai_only_valuation.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_valuation.py) (`compute_bbox_iou`, `deduplicate_assessments`, `calculate_provisional_valuation`)
- [test_backend_hardening_audit.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/tests/test_backend_hardening_audit.py) (17 targeted Priority 5 test cases)
- [model_loader.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/model_loader.py) (`EXPECTED_CATBOOST_SHA256`, `compute_file_sha256`, `verify_model_hash`, `load_catboost_model`, `clear_model_cache`)
- [pricing_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/pricing_service.py) (`MODEL_IDENTIFIER`, `PricingService`, `predict_base_price`, `predict_batch`)
- [appraisal_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/appraisal_service.py) and [human_review_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/human_review_service.py) (checked concurrency & thread-safety around `anyio.to_thread.run_sync`)

### Evidence & Documentation Files
- [FIXES_APPLIED.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/FIXES_APPLIED.md)
- [pytest_results.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/pytest_results.txt)
- [TEST_RESULTS.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/TEST_RESULTS.md)
- [BACKEND_AUDIT_REPORT.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/BACKEND_AUDIT_REPORT.md)
- [SECURITY_REVIEW.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/SECURITY_REVIEW.md)
- [DEPLOYMENT_READINESS.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/DEPLOYMENT_READINESS.md)

---

## 3. Verified Implementations (Comparison vs `FIXES_APPLIED.md`)

| Hardening Control | Implementation Location | Finding vs Spec | Classification |
|---|---|---|---|
| **Model Checkpoint Path Resolution** | `api_app.py:207-236` (`_resolve_checkpoint_path`, `_build_optional_damage_service`), `api_app.py:418-424` | CatBoost resolves `Path(__file__).resolve().parents[2] / "models" / "catboost_price_model.pkl"`. CarDD resolves local/repo-relative paths canonically via `.resolve()` and catches `TaxonomyMismatchError`. | **VERIFIED** |
| **SHA-256 Verification** | `model_loader.py:29,55-111`; live file hash check on `models/catboost_price_model.pkl` and `models/cardd_best.pt` | Pre-load streaming SHA-256 verification enforced (`0191ad31...` CatBoost, `dacbca41...` CarDD). Actual files on disk match pinned hashes identically. | **VERIFIED** |
| **Gemini Damage ID Validation** | `ai_only_gemini_service.py:439-484, 542-558` | Zero-detection Gemini hallucinations rejected (`not detections and raw_list -> False`). Unknown/fabricated `damage_id`s and duplicate ID entries rejected without positional fallback. Omitted YOLO candidates cleanly backfill with `heuristic_fallback`. | **VERIFIED** |
| **Category Matching** | `ai_only_gemini_service.py:486-493` | Strict identity check `category is not matched_det.damage_class` rejects class drift cleanly. | **VERIFIED** |
| **Duplicate Damage Handling** | `ai_only_gemini_service.py:496-514` & `ai_only_valuation.py:51-122` | Rejects `is_duplicate=True` with missing target, self-referential `duplicate_of_damage_id`, and dangling non-existent IDs. Valuation IoU deduplication preserves primary highest-deduction item and suppresses secondary duplicates. *(See cross-chunk edge case under Section 4.)* | **VERIFIED** *(with WARNING in Sec. 4)* |
| **Multi-Image Batching (>6 Photos)** | `ai_only_gemini_service.py:54, 560-726` | `MAX_GEMINI_IMAGES_PER_CALL = 6`; partitions `>6` images into `<=6`-image slices routing each chunk's exact images + candidates to `_assess_chunk()` and merging live/fallback outcomes. *(Note: binary image attachment only runs when `_injected_client is None`, which aligns with mock unit-test injection vs live SDK `types.Part.from_bytes`.)* | **VERIFIED** |
| **Fallback Provenance** | `ai_only_schemas.py:69, 130-131`, `ai_only_gemini_service.py:404`, `ai_only_valuation.py:180-198` | `assessment_source` (`"gemini_live"` / `"heuristic_fallback"`), `deduction_basis` (`"none"` / `"gemini_live"` / `"heuristic_fallback"` / `"mixed"`), and `has_fallback_heuristic_estimates` implemented with backward-compatible defaults. *(See minor mixed-note gap in Sec. 4.)* | **VERIFIED** *(with WARNING in Sec. 4)* |
| **Streaming Upload Limits** | `api_app.py:193-195, 238-344` | Chunked `64 KiB` reader aborts early with HTTP `413` on per-file (`15 MiB`), total request (`60 MiB`), `Content-Length` (`62 MiB`), or file count (`>12`) exceedance before buffering unbounded RAM; enforced on both `/api/appraisals/sessions` and `/api/ai-demo/appraisals`. | **VERIFIED** |
| **Thread Offloading** | `api_app.py:649-657, 737-744` | Both heavy endpoints offload synchronous pipelines via `await anyio.to_thread.run_sync(functools.partial(...))`. | **VERIFIED** |
| **Session Concurrency Protection** | `ai_only_service.py:97-98, 194-213` vs `appraisal_service.py:94` | `AiOnlyAppraisalService._sessions` is protected with `threading.Lock()`. *(Governed `AppraisalService._contexts` and `HumanReviewService._sessions` lack locks — see Section 4.)* | **VERIFIED** (`AI_ONLY_DEMO`) / **WARNING** (Governed `AppraisalService`) |
| **Valuation Deduction Safeguards** | `ai_only_valuation.py:125-213` | Strictly validates positive finite base price, rejects negative/NaN/Inf/inverted repair bounds, suppresses overlapping duplicates, and floors `provisional_adjusted_value_inr = max(0.0, base_price - total_deduction)` with `excessive_deduction_capped=True`. | **VERIFIED** |

---

## 4. Issues Discovered During Verification

1. **Uncommitted & Unpushed Phase 10 Hardening Changes — `WARNING`**  
   All 7 modified backend/config files, `test_backend_hardening_audit.py`, and `AutoValue_v2/08_backend_hardening/` remain uncommitted locally on `main` (`origin/main` is still at `dceaf73 Initial commit`). Anyone cloning GitHub `origin/main` right now does **not** receive Phase 10 hardening fixes.

2. **Missing Python Dependency Manifest (`requirements.txt` / `pyproject.toml`) — `WARNING`**  
   Neither the repository root nor `AutoValue_v2/05_backend/` contains `requirements.txt`, `requirements-lock.txt`, or `pyproject.toml`. Fresh clones must install backend dependencies manually from prose documentation (`fastapi`, `uvicorn`, `pydantic`, `catboost`, `ultralytics`, `google-genai`, `pillow`, `anyio`, `python-dotenv`, `pytest`, etc.).

3. **Governed `AppraisalService` / `HumanReviewService` Lacks Thread Locking While Offloaded — `WARNING`**  
   In `api_app.py:649-657`, `POST /api/appraisals/sessions` offloads `svc.start_session(...)` via `anyio.to_thread.run_sync(...)` onto AnyIO worker threads. While `AiOnlyAppraisalService` uses `self._lock = threading.Lock()`, [appraisal_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/appraisal_service.py#L94) (`self._contexts`) and [human_review_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/human_review_service.py) mutate in-memory dicts without a mutex across concurrent worker threads and synchronous FastAPI handlers (`GET` / `submit_review` / `finalize`). *(Under CPython GIL single dict assignments are atomic, though shared mutable state without a lock relies on GIL side-effects.)*

4. **Cross-Batch `duplicate_of_damage_id` Rejection in >6-Image Chunking — `WARNING`**  
   In `ai_only_gemini_service.py:696-703`, when more than 6 images are uploaded, `_assess_chunk()` passes `chunk_dets` (only detections belonging to the current 6-image chunk) into `_parse_and_validate_assessments()`. At lines `448` and `509-513`, `_parse_and_validate_assessments()` rejects any `duplicate_of_damage_id` not present in that chunk's `det_by_id`. Consequently, if image `#7` shows an angle of a defect first detected on image `#1` and Gemini sets `duplicate_of_damage_id` to the image `#1` ID, batch 2 will reject that valid cross-batch duplicate reference and fall back to heuristic estimates.

5. **Minor Note Omission for `deduction_basis == "mixed"` — `WARNING`**  
   In `ai_only_valuation.py:195-198`, when live Gemini items and backfilled heuristic items coexist, `deduction_basis="mixed"` and `has_fallback_heuristic_estimates=True` are accurately populated, though the extra non-empirical disclaimer note added at lines `191-194` (`elif sources == {"heuristic_fallback"}:`) is not appended to `valuation.validation_notes` in the `else` (`mixed`) branch (only `ai_only_gemini_service` validation warnings note the backfill).

6. **Live Multimodal Gemini & Local GPU Inference Scope Boundaries — `NOT VERIFIED`**  
   No live paid Gemini network call or CUDA GPU run was executed in this Phase 10 offline suite (`test_ai_only_comprehensive_suite.py` and `test_backend_hardening_audit.py` exercise deterministic Gemini stubs and CPU PyTorch/Ultralytics). Full held-out CarDD `test2017` (374 images) cannot execute locally because the dataset is not present in the workspace.

---

## 5. Missing Dependencies or Artifacts Check

| Item | Status | Notes |
|---|---|---|
| `models/catboost_price_model.pkl` | `VERIFIED` | Present (`2,947,865` bytes); SHA-256 `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f` exact match. |
| `models/cardd_best.pt` | `VERIFIED` | Present (`19,163,546` bytes); SHA-256 `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca` exact match. |
| `models/best.pt` / `models/yolo11s.pt` | `VERIFIED` | Retained cleanly as unconfigured generic COCO weights; rejected if pointed to as CarDD weights. |
| Python package manifest (`requirements.txt` / `pyproject.toml`) | `WARNING` | Absent from repo root and `AutoValue_v2/05_backend/`. |
| Held-out CarDD `test2017` full dataset | `NOT VERIFIED` | Not present locally (`4000`-image dataset resides externally/Colab). |

---

## 6. Security Concerns

| Control | Observed Evidence | Classification |
|---|---|---|
| No API keys in Git tracked files | `git ls-files ".env*"` shows only `.env.example` (`GEMINI_API_KEY=your_gemini_api_key_here`); `.env` is untracked and gitignored. `git grep` found zero live `AIza...` keys across tracked code (only a synthetic unit-test fixture `"AIzaTestSecretValueShouldBeRedacted123"` at `test_phase9_validation_suite.py:800`). | **VERIFIED** |
| Pre-deserialization SHA-256 verification | Both `joblib.load` (CatBoost) and `YOLO` checkpoint load verify SHA-256 before deserialization. | **VERIFIED** |
| Upload DoS protection | Chunked `64 KiB` reads + HTTP `413` caps (`15 MiB` file, `60 MiB` request, `12` images) + strict Pillow verification + `X-Content-Type-Options: nosniff`. | **VERIFIED** |
| Public hosting safeguards (CORS/TLS/Auth/Rate-limit) | CORS restricted to configured local origins (`localhost:5173`, `127.0.0.1:5173`). No built-in rate limiter, TLS termination, or endpoint authentication exists yet if exposed beyond localhost/controlled demo. | **WARNING** |
| Stale legacy root `README.md` | Root `README.md` still references legacy `app.py` and `XAI_API_KEY` whereas `AutoValue_v2/05_backend/README.md` documents the current FastAPI + Gemini + CarDD setup. | **WARNING** |

---

## 7. Differences Between Reported and Actual Test Evidence — `VERIFIED (Exact Match)`

| Check | Reported in `TEST_RESULTS.md` / `BACKEND_AUDIT_REPORT.md` | Actually Observed in `pytest_results.txt` & File System | Difference |
|---|---|---|---|
| Total Passed Tests | `403 passed, 0 failed, 0 skipped` (`35.53s`) | `403 passed, 0 failed, 0 skipped` (`35.53s`) | **None (`0`)** |
| Pre-existing Warning | `1` (`PytestRemovedIn10Warning` in `anyio`) | `1` (`PytestRemovedIn10Warning` in `anyio`) | **None (`0`)** |
| Per-File Breakdown Sum | `91+14+8+16+4+10+20+39+8+3+61+112+17 = 403` | `91+14+8+16+4+10+20+39+8+3+61+112+17 = 403` | **None (`0`)** |
| Recency vs Source Edits | Executed after final backend/test edits | `pytest_results.txt` (`22:22:20`) postdates `test_backend_hardening_audit.py` (`22:21:36`) and `api_app.py` (`22:20:43`) | **None (Current)** |
| Python Bytecode / Syntax | Not corrupted | `py_compile` clean across all `39` `.py` files in `05_backend` and `05_backend/tests` | **Verified Clean** |
| Baseline Tests Preserved | All baseline suites intact | `git status -- AutoValue_v2/05_backend/tests/` shows zero modified or deleted baseline tests; only 1 new file added | **Verified Intact** |
| Frontend Integrity | Unmodified, builds cleanly | `git diff --name-only AutoValue_v2/06_frontend` empty; `frontend_build_check.txt` shows exit code `0` (`✓ built in 13.78s`) | **Verified Intact** |

---

## 8. Recommended Corrections (For Next Phase — Do Not Apply Until Approved)

1. **Add `AutoValue_v2/05_backend/requirements.txt` (Priority: Medium)**  
   Pin reproducible backend dependencies (e.g., `fastapi`, `uvicorn`, `pydantic`, `catboost`, `scikit-learn`, `pandas`, `numpy`, `joblib`, `ultralytics`, `google-genai`, `pillow`, `anyio`, `python-dotenv`, `pytest`, `httpx`) so fresh clones install reliably.
2. **Thread-Safe `threading.Lock()` in `AppraisalService` / `HumanReviewService` (Priority: Medium)**  
   Mirror `AiOnlyAppraisalService._lock` inside `AppraisalService` (`_contexts`) and `HumanReviewService` (`_sessions`) because `/api/appraisals/sessions` now offloads `start_session()` to worker threads.
3. **Allow Cross-Chunk Duplicate Targets in `_parse_and_validate_assessments` (Priority: Medium)**  
   Pass the full session `detections` ID set as `valid_duplicate_targets` (in addition to `chunk_dets` for assessment matching) when `assess_damage()` runs multiple 6-image batches, so valid cross-angle duplicates linking batch 2 detections back to batch 1 detections are accepted cleanly.
4. **Append Fallback Note for `deduction_basis == "mixed"` in `ai_only_valuation.py` (Priority: Low)**  
   Emit a clear non-empirical backfill disclaimer note in `validation_notes` when `deduction_basis == "mixed"` (`has_fallback_heuristic_estimates=True`), matching the `"heuristic_fallback"` branch.
5. **Review & Commit Phase 10 Hardening Changes Before Full Integration Testing (Priority: High)**  
   Once small Phase 11 corrections are approved, stage, commit, and push verified changes cleanly (while keeping `.env` and gitignored binaries untracked).
