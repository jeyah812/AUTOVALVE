# AutoValue v2 — Executed Test Results (`TEST_RESULTS.md`)

All checks reported below were executed **after the final backend and test edits** on `2026-11-29`. No existing tests were skipped, disabled, or relaxed.

---

## 1. Full Backend Pytest Suite

**Command Executed:**
```powershell
python -m pytest AutoValue_v2/05_backend/tests -v --tb=short
```
**Captured Log:** [pytest_results.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/pytest_results.txt)  
**Outcome:** **403 passed, 0 failed, 0 skipped, 1 pre-existing warning in 35.53s**

| Test Module | Scope | Executed | Passed | Failed |
|---|---|---:|---:|---:|
| `test_schemas.py` | Vehicle specification & pricing contract validation | 91 | 91 | 0 |
| `test_pricing_service.py` | CatBoost inference, OOV warnings, log-sum checks | 14 | 14 | 0 |
| `test_model_loader.py` | CatBoost SHA-256 integrity, caching, fail-closed load | 8 | 8 | 0 |
| `test_numerical_consistency.py` | Prediction determinism & inverse `expm1` parity | 16 | 16 | 0 |
| `test_json_serialization.py` | Strict Pydantic JSON & NaN/Inf rejection | 4 | 4 | 0 |
| `test_regression_benchmark.py` | Golden regression benchmark parity | 10 | 10 | 0 |
| `test_damage_perception.py` | CarDD taxonomy, upload validation, adapter bounds | 20 | 20 | 0 |
| `test_human_review_governance.py` | Phase 7B human-review custody & governance locks | 39 | 39 | 0 |
| `test_phase8_services.py` | Repair catalog governance & appraisal orchestration | 8 | 8 | 0 |
| `test_fastapi_endpoints.py` | Governed FastAPI endpoint smoke & contracts | 3 | 3 | 0 |
| `test_phase9_validation_suite.py` | Authentic CarDD CPU inference & 61-case validation | 61 | 61 | 0 |
| `test_ai_only_comprehensive_suite.py` | 112-case `AI_ONLY_DEMO` end-to-end & fault suite | 112 | 112 | 0 |
| `test_backend_hardening_audit.py` | **New Priority 5 targeted audit & hardening suite** | **17** | **17** | **0** |
| **TOTAL** | **All backend regression + Phase 10 + hardening tests** | **403** | **403** | **0** |

*Warning noted (pre-existing):* `anyio\pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.`

---

## 2. Targeted Hardening Scenarios Covered (`test_backend_hardening_audit.py` — 17/17 Passing)

1. `test_relative_cardd_checkpoint_path_resolves_against_repo_root` — Verifies `models/cardd_best.pt` resolves deterministically and builds `DamageDetectionService`.
2. `test_missing_catboost_model_raises_not_found` — Missing CatBoost artifact raises `ModelNotFoundError`.
3. `test_invalid_catboost_hash_raises_integrity_error` — Tampered CatBoost pickle fails SHA-256 verification before `pickle.load`.
4. `test_missing_and_tampered_cardd_checkpoint_fail_closed` — Missing `.pt`, tampered `.pt`, and generic COCO `models/best.pt` fail SHA-256 checks (`CheckpointNotFoundError`, `CheckpointIntegrityError`, `_build_optional_damage_service() -> None`).
5. `test_rejects_fabricated_damage_ids_even_when_count_matches` — Rejects unknown Gemini `damage_id` even when item count matches YOLO count; enforces fallback provenance.
6. `test_rejects_nonempty_assessments_when_yolo_found_zero_defects` — Rejects hallucinated Gemini assessments when YOLO returned `0` detections (`parsed_valid=False`, `assessments=()`).
7. `test_rejects_category_mismatch_between_gemini_and_yolo` — Rejects class drift between Gemini and YOLO (`scratch` vs `glass_shatter`).
8. `test_rejects_invalid_duplicate_of_damage_id_references` (3 parametrized cases: `[True-None]`, `[True-det-dup-1]`, `[True-det-nonexistent]`) — Rejects incomplete, self-referential, and dangling duplicate pointers.
9. `test_more_than_six_uploaded_images_chunks_all_batches_for_gemini` — Verifies 8 uploaded photos chunk into batches of `6` and `2` images, preserving visual payloads & YOLO candidates `#7` and `#8` with `deduction_basis="gemini_live"`.
10. `test_gemini_model_failover_and_full_outage_provenance` — Verifies transient `gemini-3.8-flash` outage failover to `gemini-3.6-flash` and full-outage fallback provenance (`deduction_basis="heuristic_fallback"`, `has_fallback_heuristic_estimates=True`).
11. `test_oversized_single_file_and_oversized_total_requests_rejected_413` — Verifies HTTP `413` on `>15 MiB` file (both `/api/ai-demo/appraisals` and `/api/appraisals/sessions`), `>12` images (`13`), and `>60 MiB` total batch (`65 MiB`).
12. `test_concurrent_ai_demo_requests_isolate_sessions_safely` — Concurrent `ThreadPoolExecutor(max_workers=6)` API POST + GET calls return HTTP `201`/`200` with zero cross-session bleed.
13. `test_session_loss_after_service_restart_returns_404` — Documents and verifies single-process in-memory session reset across new app instances (`404`).
14. `test_zero_detections_and_no_image_workflows` — Verifies empty-image (`deduction_basis="none"`) and `ZERO_DETECTIONS_LOGGED` (`₹0` deduction) paths.
15. `test_excessive_damage_deduction_capped_at_zero` — Verifies multi-defect deductions exceeding base price clamp `provisional_adjusted_value_inr == 0.0` with `excessive_deduction_capped=True`.

---

## 3. Frontend Build Compatibility Check

**Command Executed:** `npm run build` inside `AutoValue_v2/06_frontend`  
**Captured Log:** [frontend_build_check.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/08_backend_hardening/frontend_build_check.txt)  
**Outcome:** `✓ built in 13.78s` (exit code `0`, `tsc --noEmit && vite build`, no frontend changes required).

---

## 4. Verification Status Matrix (Verified vs Partially Verified vs Unverified)

### Verified Locally & Passing After Final Edits
- CatBoost base price prediction, median imputation, OOV advisory, and pre-load SHA-256 integrity enforcement.
- Authentic CarDD YOLO11s (`models/cardd_best.pt`, SHA-256 `dacbca41...`) CPU inference, 6-class taxonomy guard, and rejection of COCO weights (`best.pt`, `yolo11s.pt`).
- Strict Gemini JSON schema validation, `damage_id` & category enforcement, duplicate graph validation, multi-batch `>6`-image chunking, failover (`3.8 -> 3.6`), and heuristic fallback provenance flags (`TestClient` + stubbed Gemini client).
- Governed Phase 7B/8 human-review custody, finalize lock, and unverified repair catalog exclusion.
- Streaming bounded uploads (`413` on `>15 MiB`, `>12` images, `>60 MiB`), event-loop thread offloading, and concurrent session isolation (`403/403` tests passing).
- Frontend production build (`npm run build` exit `0`).

### Partially Verified
- **Live Gemini 3.8 Flash API end-to-end calls & real GPU T4 inference in this session:** Deterministic stubs tested all Gemini JSON parsing, chunking, failover, and error paths in pytest; no live paid/network Gemini calls were fired during the offline hardening pytest run, and Colab T4 CUDA execution was previously evidenced separately on a 20-image CarDD sample rather than inside this local CPU Windows environment.
- **UI integration against hardened additive response fields:** `npm run build` verified TypeScript/Vite compilation cleanly, while interactive Chromium UI verification was not re-run after this backend-only hardening pass.

### Unverified / Out of Scope
- **Full held-out CarDD `test2017` (374 images / 785 instances) execution locally:** Full 374-image held-out dataset is not hosted in this local workspace.
- **Multi-worker / Redis-backed persistent session scaling:** Sessions remain intentionally in-memory for single-worker Uvicorn execution (`--workers 1`); multi-instance state persistence was not implemented or benchmarked.
- **Empirically verified workshop repair cost catalog:** Workshop repair pricing remains `UNVERIFIED_PENDING_EMPIRICAL_AUDIT` by governance design.
