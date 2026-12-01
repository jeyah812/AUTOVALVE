# AutoValue v2 — Deployment Readiness Assessment (`DEPLOYMENT_READINESS.md`)

**Assessment Date:** 2026-11-29  
**Target Profile:** Single-instance local / academic / controlled demo deployment (FastAPI backend + Vite/React SPA), with documented prerequisites before multi-user public cloud scale-out.

---

## 1. Fresh GitHub Clone Checklist

1. **Clone & Python dependencies:**
   - Python `3.11+` recommended; install backend packages (`fastapi`, `uvicorn`, `pydantic`, `catboost`, `ultralytics`, `google-genai`, `pillow`, `anyio`, `pytest`).
2. **Provision verified model binaries under `<repo_root>/models/`** (gitignored):
   - `models/catboost_price_model.pkl`  
     SHA-256: `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`
   - `models/cardd_best.pt`  
     SHA-256: `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
   - Do **not** point `AUTOVALUE_CARDD_CHECKPOINT_PATH` at generic COCO weights (`models/best.pt` or `models/yolo11s.pt`).
3. **Configure `.env` at repository root from `.env.example`:**
   ```env
   GEMINI_API_KEY=<your-key>
   GEMINI_MODEL_ID=gemini-3.8-flash
   AUTOVALUE_CARDD_CHECKPOINT_PATH=models/cardd_best.pt
   AUTOVALUE_CARDD_DEVICE=cpu
   AUTOVALUE_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
   ```
   Set `AUTOVALUE_CARDD_DEVICE=cuda:0` when deploying on an NVIDIA CUDA runtime (e.g., Google Colab T4).
4. **Launch backend (works from repo root or `AutoValue_v2/05_backend`):**
   ```bash
   uvicorn api_app:app --app-dir AutoValue_v2/05_backend --host 127.0.0.1 --port 8000 --workers 1
   ```
   Verify `/api/health` reports `catboost_loaded: true`, `perception_configured: true`, `gemini_configured: true`, and `gemini_model_id: "gemini-3.8-flash"`.
5. **Run verification suite & frontend build:**
   ```bash
   python -m pytest AutoValue_v2/05_backend/tests -v --tb=short
   cd AutoValue_v2/06_frontend && npm ci && npm run build
   ```

---

## 2. Operational Constraints & Known Limits

| Dimension | Current Behavior | Impact / Requirement |
|---|---|---|
| **Process Workers** | **Must run `--workers 1`** | Sessions (`AppraisalService`, `AiOnlyAppraisalService`) live in process memory (`threading.Lock`-synchronized). Multiple OS workers or restarts invalidate active `session_id`s (`HTTP 404`). |
| **Session Persistence** | Ephemeral RAM (`_sessions` dict) | Add SQLite/Redis session store + disk/object image storage before horizontal scaling or long-lived production retention. |
| **Upload Bounds** | Max 12 images, 15 MiB/file, 60 MiB/request | Exceeding limits aborts stream early with HTTP `413 Payload Too Large`. |
| **Gemini Dependency** | Multimodal network dependency | On outage, overload, or malformed JSON, backend automatically falls back cleanly with explicit `heuristic_fallback` provenance and warning notices; pricing remains safe. |
| **Repair Cost Governance** | Phase 7B/8 workshop catalog unverified | Workshop-governed final reports intentionally withhold catalog deductions (`Repair estimate unavailable`) until an empirical repair cost audit completes. |

---

## 3. Readiness Verdict

- **Ready Now for Controlled Demo & Submission Deployment (`--workers 1`):**  
  All 403 backend tests pass (deterministic unit, governance, CarDD CPU inference, concurrency, upload limits, and failure recovery checks), `.env.example` & `README` setup are portable, and `AutoValue_v2/06_frontend` compiles cleanly.
- **Required Before Public Multi-Tenant Production:**  
  1. Persistent session/image store (Redis/Postgres + S3) instead of single-process memory.  
  2. Reverse proxy TLS termination + request rate limiting on `/api/ai-demo/appraisals` & `/api/appraisals/sessions`.  
  3. Authentication / RBAC on human appraiser review endpoints if multi-user hosted.  
  4. Empirical audit of workshop repair cost catalog tables if enabling certified workshop repair estimates in strict governance mode.
