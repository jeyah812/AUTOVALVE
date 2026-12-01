# AutoValue v2 — Backend Reliability Audit Report

**Audit Scope:** Comprehensive source-code reliability, security, concurrency, and artifact reproducibility audit of `AutoValue_v2/05_backend` with surgical hardening fixes and regression validation.  
**Audit Date:** 2026-11-29  
**Constraints Respected:**
- Frozen CatBoost pricing model (`models/catboost_price_model.pkl`) and CarDD YOLO11s checkpoint (`models/cardd_best.pt`) unmodified and un-retrained.
- Zero existing tests weakened or deleted; all 386 baseline regression & AI-only suite tests preserved and passing alongside 17 new targeted hardening tests (**403 passed, 0 failed, 0 skipped, 1 pre-existing anyio/pytest10 warning**).
- Both isolated `AI_ONLY_DEMO` and governed Phase 7B/8 `HumanReviewService` workflows preserved without breaking frontend contracts (`AutoValue_v2/06_frontend` builds cleanly with zero changes).

---

## Executive Summary

| Audit Priority | Focus Area | Pre-Audit Status | Post-Hardening Status |
|---|---|---|---|
| **Priority 1** | Model artifact paths, CatBoost/CarDD SHA-256 verification, `.env.example`, clone instructions | Gap found in `.env.example` portability, relative checkpoint resolution, and `TaxonomyMismatchError` startup handling | **Verified Hardened** |
| **Priority 2** | Gemini `damage_id` matching, category parity, `duplicate_of_damage_id` graph checks, >6 image handling, heuristic provenance | Four high-impact correctness gaps found (`[:6]` image truncation, loose positional fallback, unvalidated category & duplicate target IDs, missing fallback provenance) | **Verified Hardened** |
| **Priority 3** | Valuation math, IoU deduplication, zero-detection & no-image workflows, excessive deduction capping at ₹0.00 | Core valuation math sound; fallback-vs-live provenance metadata added without mutating raw YOLO or CatBoost values | **Verified Hardened** |
| **Priority 4** | Streaming bounded uploads, HTTP 413 enforcement, event-loop offload, thread-safe session storage, session persistence | Three runtime robustness gaps found (full buffering before size check, missing request total/count caps, sync inference blocking event loop & unsynchronized `_sessions`) | **Verified Hardened** (single-process in-memory store intentionally preserved; multi-worker Redis/SQLite persistence documented as future work) |
| **Priority 5** | Targeted failure, injection, boundary, concurrency & restart tests | Covered gaps explicitly across 17 new deterministic unit and API tests | **Verified (17/17 passing; 403/403 total)** |

---

## Architecture & Component Verification Summary

1. **CatBoost Base Valuation (`model_loader.py`, `pricing_service.py`, `api_app.py`)**
   - `api_app.create_app()` loads `Path(__file__).resolve().parents[2] / "models" / "catboost_price_model.pkl"` with `verify_hash=True`.
   - `model_loader.py` verifies `EXPECTED_CATBOOST_SHA256 = "0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f"` via 64 KiB streaming SHA-256 hashing before unpickling, checks structure & `feature_names_in_`, and raises `ModelNotFoundError` / `ModelIntegrityError` fail-closed.
2. **CarDD Damage Perception (`yolo_inference_adapter.py`, `damage_service.py`, `damage_exceptions.py`)**
   - `UltralyticsYoloAdapter` verifies `EXPECTED_CARDD_SHA256 = "dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca"` before loading weights and rejects generic COCO weights (`models/best.pt`, `models/yolo11s.pt`).
   - Exact six CarDD classes (`dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`) validated via `validate_cardd_class_names`.
   - Hardened `_resolve_checkpoint_path()` resolves relative `AUTOVALUE_CARDD_CHECKPOINT_PATH` entries (such as `models/cardd_best.pt`) against repo root regardless of launch CWD, and `_build_optional_damage_service()` catches `TaxonomyMismatchError` cleanly alongside checkpoint errors.
3. **Isolated AI-Only Appraisal (`ai_only_gemini_service.py`, `ai_only_valuation.py`, `ai_only_service.py`, `ai_only_schemas.py`)**
   - Strict contract validation on every Gemini `assess_damage` JSON response.
   - Multi-image chunking (`MAX_GEMINI_IMAGES_PER_CALL = 6`) sends batches sequentially so uploaded images `#7+` and their YOLO candidates retain their exact visual evidence instead of silent truncation.
   - Explicit `assessment_source` (`"gemini_live" | "heuristic_fallback"`) and `deduction_basis` (`"none" | "gemini_live" | "heuristic_fallback" | "mixed"`) surfaced in additive schema fields with full backward compatibility.
4. **Governed Human-Review Appraisal (`appraisal_service.py`, `human_review_service.py`, `governance_service.py`, `repair_service.py`)**
   - Remains isolated from `AI_ONLY_DEMO`; refuses finalization when detections remain `PENDING_REVIEW`, rejects body-injected `HumanReviewResult` payloads with HTTP `422`, and keeps strict governance repair behavior intact.
   - Shares the hardened streaming multipart upload validator (`_parse_and_ingest_uploads`) enforcing `15 MiB` per-file, `60 MiB` total request (`MAX_TOTAL_UPLOAD_BYTES`), and `12` images (`MAX_IMAGES_PER_REQUEST`) bounds with HTTP `413`.

---

## Companion Evidence Files

- [ISSUES_FOUND.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/ISSUES_FOUND.md) — Detailed root-cause register of every issue discovered (ISS-01 to ISS-08).
- [FIXES_APPLIED.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/FIXES_APPLIED.md) — Exact surgical changes per file and backward-compatibility analysis.
- [TEST_RESULTS.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/TEST_RESULTS.md) — Full pytest (`403 passed`) & frontend `npm run build` execution evidence plus verified/partially verified/unverified matrix.
- [SECURITY_REVIEW.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/SECURITY_REVIEW.md) — Secret handling, path traversal, MIME/payload exhaustion, CORS, and injection defenses.
- [DEPLOYMENT_READINESS.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/DEPLOYMENT_READINESS.md) — Fresh-clone setup checklist, single-process limits, and production readiness assessment.
- Raw logs: [pytest_results.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/pytest_results.txt), [frontend_build_check.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/frontend_build_check.txt)
