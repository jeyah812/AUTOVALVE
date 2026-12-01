# Phase 11.3 — Clean Virtual Environment Verification (`CLEAN_INSTALL_REPORT.md`)

**Objective:** Verify documented dependency installation, conflict checks, module imports, documented server startup, and health check inside an isolated temporary Python `3.11.9` virtual environment (`%TEMP%\av_phase11_3_venv`) without modifying the global Python environment.

---

| Test ID | Preconditions | Exact Action / Command | Expected Outcome | Actual Outcome | Status |
|---|---|---|---|---|---|
| **CI-01** | Fresh venv `%TEMP%\av_phase11_3_venv` (`Python 3.11.9`) | `python -m pip install -r AutoValue_v2/05_backend/requirements.txt` | All 18 pinned direct dependencies + transitive wheels install with exit code `0`. | Installed cleanly; `PIP_INSTALL_EXIT=0`. | **PASS** |
| **CI-02** | Clean venv post-install | `python -m pip check` | `No broken requirements found.`, exit code `0`. | `No broken requirements found.`, `PIP_CHECK_EXIT=0`. *(Note: Unlike global Python, isolated venv shows 0 conflicts.)* | **PASS** |
| **CI-03** | Clean venv post-install | `import fastapi, pydantic, catboost, ultralytics, google.genai, api_app, pricing_service, ai_only_service, appraisal_service` | All third-party & project modules import cleanly without error. | `IMPORTS_OK: 0.165.0 2.13.4 1.2.10 8.4.216`, `IMPORTS_EXIT=0`. | **PASS** |
| **CI-04** | Clean venv + verified `models/` artifacts | `<venv>\python.exe -m uvicorn api_app:app --app-dir AutoValue_v2/05_backend --host 127.0.0.1 --port 8000` | Server starts cleanly on `127.0.0.1:8000` with CatBoost + CarDD weights loaded. | Server bound and listening cleanly on `127.0.0.1:8000`. | **PASS** |
| **CI-05** | Clean-venv backend listening | `GET http://127.0.0.1:8000/api/health` | HTTP `200`; `catboost_loaded: true`, `perception_configured: true`, `gemini_configured: true`, expected hashes matching. | HTTP `200`; JSON returned exact CatBoost SHA-256 (`0191ad31...`), CarDD SHA-256 (`dacbca41...`), `gemini_model_id: "gemini-3.8-flash"`, `repair_catalog_verification_status: "UNVERIFIED_PENDING_EMPIRICAL_AUDIT"`. | **PASS** |

*Evidence log:* [command_results.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_3/command_results.txt)  
*Teardown note:* Temporary `%TEMP%\av_phase11_3_venv` was cleanly removed after all Phase 11.3 checks concluded.
