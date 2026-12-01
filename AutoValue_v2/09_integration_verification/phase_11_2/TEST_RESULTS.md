# Phase 11.2 — Regression & Build Test Results (`TEST_RESULTS.md`)

**Execution Timestamp:** `2026-11-29` (after all final edits)

---

## 1. Backend Test Suite Execution (`pytest`)

**Command:**
```powershell
python -m pytest AutoValue_v2/05_backend/tests -v --tb=short
```
**Log Artifact:** [pytest_results.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_2/pytest_results.txt)  
**Actual Result:** **`408 passed, 0 failed, 0 skipped, 1 pre-existing warning in 37.27s`**

| Test File | Passed | Failed | Skipped | Notes |
|---|---:|---:|---:|---|
| `test_schemas.py` | 91 | 0 | 0 | Baseline preserved |
| `test_pricing_service.py` | 14 | 0 | 0 | Baseline preserved |
| `test_model_loader.py` | 8 | 0 | 0 | Baseline preserved |
| `test_numerical_consistency.py` | 16 | 0 | 0 | Baseline preserved |
| `test_json_serialization.py` | 4 | 0 | 0 | Baseline preserved |
| `test_regression_benchmark.py` | 10 | 0 | 0 | Baseline preserved |
| `test_damage_perception.py` | 20 | 0 | 0 | Baseline preserved |
| `test_human_review_governance.py` | 39 | 0 | 0 | Baseline preserved |
| `test_phase8_services.py` | 8 | 0 | 0 | Baseline preserved |
| `test_fastapi_endpoints.py` | 3 | 0 | 0 | Baseline preserved |
| `test_phase9_validation_suite.py` | 61 | 0 | 0 | Baseline preserved |
| `test_ai_only_comprehensive_suite.py` | 112 | 0 | 0 | Baseline preserved |
| `test_backend_hardening_audit.py` | **22** | 0 | 0 | `17` Phase 10 + **`5` new Phase 11.2 tests** |
| **TOTAL** | **408** | **0** | **0** | **+5 new tests, 0 weakened assertions** |

### New Phase 11.2 Targeted Tests Added (`TestPhase112TargetedCorrections` — 5/5 Passed)
1. `test_cross_batch_duplicate_reference_is_accepted_and_deduplicated` — Verifies 8 uploaded photos split `[6, 2]` allow batch 2 (`det-b2-7`) to reference `duplicate_of_damage_id="det-b1-1"` in batch 1, retaining `GEMINI_LIVE` status and suppressing duplicate deduction cleanly.
2. `test_intra_batch_and_cross_batch_cyclic_duplicates_rejected` — Verifies both intra-batch (`A -> B -> A`) and cross-batch (`batch 1 -> batch 2 -> batch 1`) cyclic duplicate graphs are rejected cleanly and reverted to `heuristic_fallback` with cycle warnings.
3. `test_mixed_fallback_explanation_preserves_provenance` — Verifies live + backfilled items compute `deduction_basis="mixed"`, `has_fallback_heuristic_estimates=True`, explicit mixed note in `validation_notes`, `assessment_source` fields in Gemini final payload, and non-verified heuristic annotations in fallback narrative.
4. `test_concurrent_governed_sessions_and_shared_session_locking` — Verifies 6 parallel governed session workflows (`POST /sessions`, `409` premature finalize check, `/review`, `/finalize`) plus 8-thread contention on a single shared session cleanly preserve custody and finalize without race failures.
5. `test_dependency_manifest_is_present_and_pinned` — Verifies `AutoValue_v2/05_backend/requirements.txt` exists, pins packages via `==`, covers core backend packages, and excludes binary model weights.

*Pre-existing warning observed:* `anyio\pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.`

---

## 2. Frontend Production Build (`vite build`)

**Command:** `npm run build` inside `AutoValue_v2/06_frontend`  
**Log Artifact:** [frontend_build.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_2/frontend_build.txt)  
**Actual Result:** **Exit code `0`, `✓ built in 16.73s`** (`dist/assets/index-DOZIC3K_.css 31.88 kB`, `dist/assets/index-D1B9qIvQ.js 719.69 kB`; non-blocking Vite chunk-size advisory >500 kB pre-existing).
