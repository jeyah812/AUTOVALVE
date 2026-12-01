# AutoValue v2 — Audit Issues Register (`ISSUES_FOUND.md`)

Eight concrete reliability, correctness, resource-safety, and reproducibility issues were identified during source inspection of `AutoValue_v2/05_backend` and repository configuration files.

---

## ISS-01 (High) — Non-portable `.env.example`, CWD-sensitive CarDD path resolution, and uncaught `TaxonomyMismatchError`
- **Locations:** `.env.example`, `AutoValue_v2/05_backend/api_app.py` (`_build_optional_damage_service`)
- **Finding:**
  1. `.env.example` referenced a machine-specific Windows path (`C:\Users\Harshini Darshan\...`) and an obsolete `GCP_API_KEY=` entry instead of `GEMINI_MODEL_ID=gemini-3.8-flash` and portable `models/cardd_best.pt`.
  2. When launching Uvicorn from `AutoValue_v2/05_backend`, setting relative `AUTOVALUE_CARDD_CHECKPOINT_PATH=models/cardd_best.pt` resolved relative to `05_backend` rather than repository root, disabling perception unexpectedly.
  3. `_build_optional_damage_service()` caught `CheckpointNotFoundError`, `CheckpointIntegrityError`, and `InferenceBackendError`, but did **not** catch sibling exception `TaxonomyMismatchError` (`damage_exceptions.py`), risking an unhandled crash at API startup if an incompatible `.pt` ever matched or triggered class checks.
- **Resolution:** Updated `.env.example`; added `_resolve_checkpoint_path()` resolving relative paths against repository root (`Path(__file__).resolve().parents[2]`) and canonicalizing with `.resolve()`; added `TaxonomyMismatchError` + structured warning logging in `_build_optional_damage_service()`.

---

## ISS-02 (Critical) — Permissive Gemini assessment parsing allowed fabricated IDs, zero-detection hallucinations, category drift, and invalid duplicate graphs
- **Location:** `AutoValue_v2/05_backend/ai_only_gemini_service.py` (`_parse_and_validate_assessments`)
- **Finding:**
  1. When `len(raw_list) == len(detections)`, positional fallback accepted arbitrary/fabricated `damage_id` strings instead of strictly verifying membership in `det_by_id`.
  2. When YOLO detected **0 defects** (`not detections`) or IDs didn't match cleanly, phantom assessments were not explicitly rejected with structured errors.
  3. Gemini's returned `damage_category` was not strictly compared against `matched_det.damage_class`, allowing silent class drift (e.g., turning a YOLO `scratch` into `glass_shatter` repair pricing).
  4. Duplicate linking allowed `is_duplicate=True` with missing `duplicate_of_damage_id`, self-referential `duplicate_of_damage_id == damage_id`, or dangling non-existent IDs.
- **Resolution:** Replaced permissive alignment with strict fail-closed validation on every candidate ID, category equality, duplicate graph validity, duplicate-key uniqueness, and zero-detection rejection, while cleanly backfilling any validly omitted YOLO candidate with explicit `assessment_source="heuristic_fallback"` provenance.

---

## ISS-03 (High) — Silent image truncation (`[:6]`) dropped visual context for uploaded photos #7+
- **Location:** `AutoValue_v2/05_backend/ai_only_gemini_service.py` (`assess_damage`)
- **Finding:** `assess_damage()` truncated `uploaded_images` via `list(uploaded_images)[:6]`. Any upload batch containing 7 to 12 photos stripped visual image parts for photos #7+ while still passing their YOLO candidates in JSON.
- **Resolution:** Introduced `MAX_GEMINI_IMAGES_PER_CALL = 6` and chunked batching (`_assess_chunk`) so each `<=6`-image batch carries its exact corresponding `UploadedImage` subset and `DamageDetection` candidates, preserving visual grounding across all uploaded photos (`<=12`).

---

## ISS-04 (Medium) — Missing item-level & valuation-level heuristic fallback provenance
- **Location:** `AutoValue_v2/05_backend/ai_only_schemas.py`, `AutoValue_v2/05_backend/ai_only_valuation.py`, `AutoValue_v2/05_backend/ai_only_gemini_service.py`
- **Finding:** When Gemini fell back or backfilled a missing detection with `_build_fallback_assessments()`, resulting `AiDamageAssessmentItem` and `AiProvisionalValuation` records had no machine-readable indicator showing whether repair deductions came from live multimodal Gemini assessment or deterministic heuristic estimates.
- **Resolution:** Added backward-compatible `assessment_source` (`"gemini_live" | "heuristic_fallback"`) on `AiDamageAssessmentItem` and `deduction_basis` (`"none" | "gemini_live" | "heuristic_fallback" | "mixed"`) + `has_fallback_heuristic_estimates: bool` on `AiProvisionalValuation`, plus an explicit validation note whenever fallback estimates contribute to deductions.

---

## ISS-05 (High) — Unbounded `await upload.read()` buffering before file-size rejection & missing request-level upload caps
- **Location:** `AutoValue_v2/05_backend/api_app.py` (`create_appraisal_session`, `run_ai_demo_appraisal`)
- **Finding:**
  1. Endpoints awaited `upload.read()` in full into process memory before checking the `15 MiB` `MAX_IMAGE_BYTES` limit, exposing memory amplification under large uploads.
  2. Endpoints imposed no total payload size cap or image count limit per request, allowing 50+ multi-megabyte uploads in one request.
  3. Oversized uploads produced generic `ImageValidationError` (422) rather than proper HTTP `413 Payload Too Large`.
- **Resolution:** Implemented `_read_upload_bounded()` (`64 KiB` chunked async reads + `upload.size` check) and `_parse_and_ingest_uploads()` (`Content-Length` pre-check, `MAX_IMAGES_PER_REQUEST = 12`, `MAX_TOTAL_UPLOAD_BYTES = 60 MiB`) returning HTTP `413` early on both governed and AI-only endpoints before buffering excessive bytes.

---

## ISS-06 (Medium) — Synchronous CPU inference & blocking HTTP calls run on FastAPI event loop; unsynchronized in-memory session dictionary
- **Location:** `AutoValue_v2/05_backend/api_app.py`, `AutoValue_v2/05_backend/ai_only_service.py`
- **Finding:**
  1. `async def create_appraisal_session` and `async def run_ai_demo_appraisal` invoked CPU-heavy CatBoost/YOLO/Gemini synchronous pipelines directly on the Uvicorn event loop thread, stalling `/api/health` and concurrent requests.
  2. `AiOnlyAppraisalService._sessions` (`dict[str, _AiDemoSessionRecord]`) was mutated/read without a `threading.Lock()` once thread-offloaded.
- **Resolution:** Offloaded both pipelines via `await anyio.to_thread.run_sync(functools.partial(...))` and guarded all reads/writes of `AiOnlyAppraisalService._sessions` with `threading.Lock()`.

---

## ISS-07 (Low / Architectural Note) — Ephemeral single-process in-memory session state
- **Locations:** `AutoValue_v2/05_backend/ai_only_service.py`, `AutoValue_v2/05_backend/human_review_service.py` / `appraisal_service.py`
- **Finding:** Session records (`_sessions` dictionaries) live solely in process memory. Server restarts or multi-worker Uvicorn scaling (`--workers > 1`) drop or split sessions across workers (`HTTP 404`).
- **Status:** Documented clearly in `AutoValue_v2/05_backend/README.md` and `DEPLOYMENT_READINESS.md`; tested explicitly (`test_session_loss_after_service_restart_returns_404`). Intentionally kept in-memory per constraints (no database dependency added).

---

## ISS-08 (Medium) — Fresh-clone model & backend setup instructions were stale
- **Location:** `AutoValue_v2/05_backend/README.md`
- **Finding:** `05_backend/README.md` still contained an outdated Phase 7A note stating `cardd_best.pt` was unavailable locally and lacked unified Phase 8–10 instructions covering `.env.example`, CatBoost & CarDD SHA-256 verification, and upload/session limits. (Note: legacy root `README.md` for older `app.py` was left unmodified to avoid touching unrelated root docs; `05_backend/README.md` now documents current backend setup clearly.)
- **Resolution:** Updated `AutoValue_v2/05_backend/README.md` with fresh-clone artifact paths, SHA-256 hashes, `.env` instructions, startup/test commands, and runtime limits.
