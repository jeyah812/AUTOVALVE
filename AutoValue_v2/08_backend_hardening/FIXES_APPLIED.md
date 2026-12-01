# AutoValue v2 — Hardening Fixes Applied (`FIXES_APPLIED.md`)

All edits are strictly surgical and additive, preserving every public REST route, CatBoost/YOLO artifact integrity check, Phase 7B/8 human-review governance rule, and frontend API contract.

---

## 1. `.env.example` (Portable Fresh-Clone Configuration)
- Replaced deprecated `GCP_API_KEY=` with `GEMINI_MODEL_ID=gemini-3.8-flash`.
- Replaced machine-specific absolute Windows path `C:\Users\Harshini Darshan\...` with portable relative `AUTOVALUE_CARDD_CHECKPOINT_PATH=models/cardd_best.pt`.
- Left `.env` secrets strictly untracked and unprinted.

## 2. `AutoValue_v2/05_backend/ai_only_schemas.py`
- Added backward-compatible fields with safe defaults:
  - `AiDamageAssessmentItem.assessment_source: Literal["gemini_live", "heuristic_fallback"] = "gemini_live"`
  - `AiProvisionalValuation.deduction_basis: Literal["none", "gemini_live", "heuristic_fallback", "mixed"] = "none"`
  - `AiProvisionalValuation.has_fallback_heuristic_estimates: bool = False`

## 3. `AutoValue_v2/05_backend/ai_only_valuation.py`
- Updated `calculate_provisional_valuation()` to inspect `counted_sources` across non-duplicate counted items and set:
  - `"none"` when zero counted deductions exist
  - `"gemini_live"` when all counted items came from live Gemini
  - `"heuristic_fallback"` when all counted items came from deterministic heuristic fallback
  - `"mixed"` when live items and backfilled heuristic items both contribute
- Appends an explicit non-empirical warning note whenever `has_fallback_heuristic_estimates=True`.

## 4. `AutoValue_v2/05_backend/ai_only_gemini_service.py`
- Defined `MAX_GEMINI_IMAGES_PER_CALL = 6`.
- Updated `_build_fallback_assessments()` to mark every synthesized item with `assessment_source="heuristic_fallback"`.
- Hardened `_parse_and_validate_assessments()`:
  - Immediately returns `(False, (), (...))` if Gemini emits non-empty assessments when `detections` is empty.
  - Rejects unknown/fabricated `damage_id`s not in `det_by_id` (no longer falls back to positional index assignment).
  - Rejects duplicate `damage_id` keys within the same Gemini JSON array.
  - Rejects mismatches where Gemini `damage_category != matched_det.damage_class`.
  - Rejects `is_duplicate=True` without `duplicate_of_damage_id`, self-referential `duplicate_of_damage_id == damage_id`, and dangling `duplicate_of_damage_id` targets absent from `det_by_id`.
  - Explicitly backfills any YOLO detection legitimately omitted by Gemini using `assessment_source="heuristic_fallback"` and adds a warning.
- Extracted `_assess_chunk()` and updated `assess_damage()` to slice uploads into chunks of at most `6` images, matching each chunk's `UploadedImage` objects and corresponding `DamageDetection` candidates so images `#7+` are never truncated or deprived of visual pixels.
- Preserves exact live/fallback merge behavior across multi-chunk calls (`GEMINI_LIVE`, `FALLBACK_DETERMINISTIC`, model failover `3.8 -> 3.6`, combined warnings & excerpts).

## 5. `AutoValue_v2/05_backend/ai_only_service.py`
- Added `self._lock = threading.Lock()` protecting `self._sessions` reads/writes across concurrent worker threads (`run_appraisal`, `get_report`, `get_uploaded_image`).

## 6. `AutoValue_v2/05_backend/api_app.py`
- Added `_resolve_checkpoint_path()` resolving existing files via `.resolve()` and falling back to repo root (`Path(__file__).resolve().parents[2] / candidate`) so relative `AUTOVALUE_CARDD_CHECKPOINT_PATH=models/cardd_best.pt` works from any working directory.
- Added `TaxonomyMismatchError` catch + structured `_LOGGER.warning` log inside `_build_optional_damage_service()`.
- Added request-level & streaming upload protection:
  - Constants: `MAX_IMAGES_PER_REQUEST = 12`, `MAX_TOTAL_UPLOAD_BYTES = 60 * 1024 * 1024`, `_UPLOAD_CHUNK_BYTES = 65536`.
  - `_read_upload_bounded()` reads in `64 KiB` chunks and raises HTTP `413` early if `upload.size`, cumulative file size (`15 MiB`), or cumulative request bytes (`60 MiB`) are exceeded before buffering full payloads in RAM.
  - `_parse_and_ingest_uploads()` checks `Content-Length` header, image count limit (`12`), and validates JSON (`spec_json`, `views_json`) prior to reading image streams; applied identically to both `POST /api/appraisals/sessions` and `POST /api/ai-demo/appraisals`.
- Offloaded blocking `svc.start_session(...)` and `ai_svc.run_appraisal(...)` calls off the FastAPI asyncio event loop with `await anyio.to_thread.run_sync(functools.partial(...))`.

## 7. `AutoValue_v2/05_backend/README.md`
- Replaced stale Phase 7A placeholder note with accurate Phase 8–10 fresh-clone setup instructions (`models/catboost_price_model.pkl`, `models/cardd_best.pt`, SHA-256 verification expectations, `.env.example`, startup/pytest commands, upload limits, and ephemeral session scope).

## 8. `AutoValue_v2/05_backend/tests/test_backend_hardening_audit.py`
- Added 17 targeted automated tests covering all Priority 5 verification scenarios cleanly without modifying or weakening any existing test file.
