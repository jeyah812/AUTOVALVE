# Phase 11.4 — Backend Regression Suite Results (`BACKEND_REGRESSION_RESULTS.md`)

**Executed:** `2026-11-29` after frontend provenance edits (`0` backend code changes).  
**Command:** `python -m pytest AutoValue_v2/05_backend/tests -v --tb=short`  
**Captured Log:** [backend_pytest_results.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_4/backend_pytest_results.txt)

---

## Outcome Summary
- **Exit Code:** **`0`** (`PYTEST_EXIT=0`)
- **Counts:** **`408 passed, 0 failed, 0 skipped, 1 pre-existing warning in 57.42s`**
- **Baseline Match:** Exact match to Phase 11.2 (`408 passed, 0 failed, 0 skipped`); zero tests removed, disabled, or relaxed.

| Test Module | Passed | Failed | Skipped |
|---|---:|---:|---:|
| `test_schemas.py` | 91 | 0 | 0 |
| `test_pricing_service.py` | 14 | 0 | 0 |
| `test_model_loader.py` | 8 | 0 | 0 |
| `test_numerical_consistency.py` | 16 | 0 | 0 |
| `test_json_serialization.py` | 4 | 0 | 0 |
| `test_regression_benchmark.py` | 10 | 0 | 0 |
| `test_damage_perception.py` | 20 | 0 | 0 |
| `test_human_review_governance.py` | 39 | 0 | 0 |
| `test_phase8_services.py` | 8 | 0 | 0 |
| `test_fastapi_endpoints.py` | 3 | 0 | 0 |
| `test_phase9_validation_suite.py` | 61 | 0 | 0 |
| `test_ai_only_comprehensive_suite.py` | 112 | 0 | 0 |
| `test_backend_hardening_audit.py` | 22 | 0 | 0 |
| **TOTAL** | **408** | **0** | **0** |

*Warning noted (pre-existing):* `anyio\pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.`
