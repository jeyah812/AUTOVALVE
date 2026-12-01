# Phase 11.4 — Issues & Blockers Found (`ISSUES_FOUND.md`)

---

## 1. Blocker — Live Chrome DevTools Connection Unavailable (`BLK-114-01`)
- **Severity:** Blocker for automated interactive Chrome verification
- **Observed Error:** `Could not connect to Chrome... Cause: Could not find DevToolsActivePort for chrome at C:\Users\Harshini Darshan\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`
- **Impact:** Live DOM/browser rendering, screenshot capture, and interactive click-through of items 1–11 could not be executed programmatically in Chrome (`BROWSER_WALKTHROUGH.md`).

---

## 2. Environment Startup Observation — Bare `uvicorn` vs `python -m uvicorn` on Dual-Python Windows (`OBS-114-01`)
- **Location Reference:** `AutoValue_v2/05_backend/README.md` (documents `uvicorn api_app:app ...` alongside `python -m pytest ...`)
- **Reproduction:** Running bare `uvicorn api_app:app --app-dir AutoValue_v2/05_backend --host 127.0.0.1 --port 8000` on a Windows host with both Python 3.13 (`Scripts\uvicorn.exe` on `PATH`) and Python 3.11 (`catboost` installed) launched Python 3.13's `uvicorn.exe` and failed startup with `ModuleNotFoundError: No module named 'catboost'`.
- **Workaround / Recommended Doc Note:** Launching via `python -m uvicorn api_app:app --app-dir AutoValue_v2/05_backend --host 127.0.0.1 --port 8000` (or activating the project `.venv` first) binds cleanly to the exact Python 3.11 environment and succeeds (`Uvicorn running on http://127.0.0.1:8000`). Left untouched cleanly because backend/README docs were out of Phase 11.4 frontend scope.

---

## 3. Resolved Issue From Phase 11.3 — `ISS-FE-01` (Frontend Provenance Visibility)
- **Status:** **RESOLVED in Code & Build (`npx tsc --noEmit` & `npm run build` pass); Live Browser Render Pending Chrome Connection**
- `src/api/types.ts` and `src/components/appraisal/AiDemoReportStep.tsx` now support and display `deduction_basis` (`gemini_live`, `heuristic_fallback`, `mixed`, `none`, plus safe handling of missing/unknown strings), `has_fallback_heuristic_estimates` banner alerts, and per-item `assessment_source` badges without changing valuation calculations or backend contracts.
