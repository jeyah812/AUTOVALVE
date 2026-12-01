# Phase 11.3 — Concurrency & Session Isolation Verification (`CONCURRENCY_VERIFICATION.md`)

**Target:** Live FastAPI server on `http://127.0.0.1:8000` (running clean-venv single-worker Uvicorn `--workers 1` with `AppraisalService` & `HumanReviewService` `threading.RLock()` hardening).

---

| Test ID | Scenario | Exact Execution | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **CONC-01** | 6 concurrent independent governed sessions | `ThreadPoolExecutor(max_workers=6)` executing full `POST /api/appraisals/sessions` -> `POST /review` -> `POST /finalize` with unique `km_driven` (`10000`..`30000`) | All 6 complete with `201/200/200`, 6 distinct `session_id`s, zero cross-session `km_driven` bleed, zero deadlocks. | `unique_session_ids=6`, `all_km_matched=true`, all 6 sessions returned `create=201`, `review=200`, `finalize=200` matching exact `expected_km`. | **201 / 200 / 200** | **PASS** |
| **CONC-02** | Concurrent operations against 1 shared governed session | `ThreadPoolExecutor(max_workers=6)` simultaneously dispatching `2x POST /review`, `3x GET /sessions/{id}`, and `1x POST /finalize` on shared `session_id` | Zero unhandled exceptions, deadlocks, or torn session reads; per-session `RLock` serializes transitions safely. | All 6 operations exited HTTP `200`; all `GET` responses returned matching `session_id` cleanly (`sid_match=true`); zero deadlocks or lock timeouts. | **200** | **PASS** |

*Evidence source:* [live_results.json](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_3/live_results.json) (lines 189–277).
