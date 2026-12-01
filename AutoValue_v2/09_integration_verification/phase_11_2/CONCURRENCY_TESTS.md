# Phase 11.2 — Governed & AI-Only Concurrency Verification (`CONCURRENCY_TESTS.md`)

**Scope:** Thread-safety analysis and concurrent load verification across both FastAPI pipelines offloaded onto worker threads via `anyio.to_thread.run_sync(...)`.

---

## 1. Concurrency Design Implemented

| Service | Shared Mutable State | Lock Design | Guarantees |
|---|---|---|---|
| `HumanReviewService` | `_sessions`, `_custody_ledger` | `self._lock = threading.RLock()` | Atomic dual-dict session creation, thread-safe reads (`get_session`, `verify_custody_state`), and serialized read-validate-write transitions in `_submit_review_decisions_locked()`. |
| `AppraisalService` | `_contexts`, `_session_locks` | Global `self._lock = threading.RLock()` + per-session `RLock` (`_get_session_lock`) | Distinct `session_id`s run in parallel across AnyIO worker threads; concurrent `get_session_state`, `submit_review`, and `finalize_appraisal` operations on the same `session_id` serialize deterministically without torn `latest_result` / `final_report` states. |
| `AiOnlyAppraisalService` | `_sessions` | `self._lock = threading.Lock()` | Concurrent isolated `AI_ONLY_DEMO` sessions store and read reports without dictionary mutation races or cross-session leakage. |

---

## 2. Executed Concurrency Tests

1. **`test_concurrent_ai_demo_requests_isolate_sessions_safely`** (`6` concurrent `ThreadPoolExecutor` workers against FastAPI `TestClient`):
   - **Verified:** All 6 `POST /api/ai-demo/appraisals` return HTTP `201`, produce 6 unique `session_id`s, and subsequent `GET` lookups return each request's exact `km_driven` specification with zero cross-session bleed.
2. **`test_concurrent_governed_sessions_and_shared_session_locking`** (`6` concurrent end-to-end workers + `8` shared-session contending workers):
   - **Multi-Session API Flow (`TestClient`):** All 6 workers concurrently executed `POST /api/appraisals/sessions` (`201`) -> `POST /finalize` premature governance check (`409 Conflict`) -> `POST /review` (`200`) -> `POST /finalize` (`200`), producing 6 distinct sessions with intact `km_driven`, `confirmed_yolo_defects_count == 1`, and strict `Repair estimate unavailable` tier-3 status.
   - **Single-Session Shared Contention:** Launched 8 concurrent tasks alternating `submit_review(...)` and `get_session_state(...)` against one shared `session_id` in `AppraisalService`, followed by `finalize_appraisal(shared_session.session_id)`. Completed cleanly with zero exceptions, consistent custody state, and verified final defect count (`1`).

---

## 3. Remaining Operational Boundary

All three session stores remain intentionally **single-process in-memory** stores protected by `threading` locks. Multi-worker deployments (`uvicorn --workers > 1`) or multi-container autoscaling still require an external shared store (e.g., Redis/PostgreSQL + persistent object storage). Run local/demo Uvicorn with `--workers 1`.
