# AutoValue v2 — Security Review (`SECURITY_REVIEW.md`)

**Review Scope:** Input handling, secrets hygiene, artifact deserialization safety, CORS/headers, upload DoS protections, and prompt/JSON injection defenses across `AutoValue_v2/05_backend`.

---

## 1. Secrets & Credential Handling
- **Server-only API key custody:** `GEMINI_API_KEY` is loaded strictly inside backend processes (`load_dotenv(override=False)`) and checked as a boolean (`gemini_configured`) in `/api/health`; raw key values are never returned in HTTP payloads, logs, or frontend artifacts (`AutoValue_v2/06_frontend`).
- **Gitignore & template hygiene:** Verified `.gitignore` ignores `.env`, `.env.*`, `*.key`, `*.pem`, `*.pt`, `models/catboost_price_model.pkl`, and `models/best.pt`, while preserving `!.env.example`.
- **Clean `.env.example`:** Removed stale `GCP_API_KEY=` and hardcoded local `C:\Users\Harshini Darshan\...` path in `.env.example`; no secrets exist in `.env.example` or any evidence artifact in `08_backend_hardening/`.

## 2. Model Artifact Integrity & Deserialization Defense
- **CatBoost pickle safety (`model_loader.py`):** Because Python `pickle` can execute arbitrary payloads if tampered with, `load_catboost_model(verify_hash=True)` computes streaming SHA-256 across the model artifact and asserts exact equality against `EXPECTED_CATBOOST_SHA256` **before** calling `pickle.load()`.
- **CarDD checkpoint safety (`yolo_inference_adapter.py`):** Computes streaming SHA-256 before loading `YOLO(checkpoint_path)` (`weights_only`/PyTorch load safety) and asserts `EXPECTED_CARDD_SHA256 = dacbca41...`, explicitly rejecting generic COCO checkpoints (`models/best.pt`, `models/yolo11s.pt`) and unexpected class mappings (`TaxonomyMismatchError`).

## 3. Multipart Upload & Memory Exhaustion (`api_app.py`)
- **Bounded chunked streaming:** `_read_upload_bounded()` reads multipart streams in `64 KiB` chunks instead of unbounded `await upload.read()`, aborting immediately with **HTTP 413** when either:
  - any file exceeds `MAX_IMAGE_BYTES` (`15 MiB`), or
  - cumulative payload bytes exceed `MAX_TOTAL_UPLOAD_BYTES` (`60 MiB`), or
  - `Content-Length` exceeds `60 MiB + 2 MiB` multipart framing overhead, or
  - file count exceeds `MAX_IMAGES_PER_REQUEST` (`12`).
- **Strict image decoding (`image_validation.py`):** Validates MIME allowlist (`image/jpeg`, `image/png`, `image/webp`), checks decoded magic bytes / Pillow integrity (`verify()`), and rejects corrupt or malformed image streams cleanly (`HTTP 422`).
- **Image serving headers:** Uploaded session images and example images return `X-Content-Type-Options: nosniff`, and `/api/model-lab/examples/{file_name}` explicitly blocks `/`, `\`, `..` path traversal and verifies `.resolve()` confinement inside `_EXAMPLES_DIR`.

## 4. API Contract & Injection Controls
- **Strict Pydantic `extra="forbid"` & `allow_inf_nan=False`:** Both `AiOnlySchema` and governed schemas reject unknown fields and non-finite `NaN`/`Inf` floats.
- **Governed finalize immutability:** `POST /api/appraisals/sessions/{session_id}/finalize` rejects any non-empty request body with **HTTP 422**, preventing clients from injecting spoofed `HumanReviewResult` objects.
- **Prompt/JSON output containment (`ai_only_gemini_service.py`):** Gemini outputs cannot introduce ungrounded defect IDs, alter YOLO defect classes, create self-referential/dangling duplicate links, or inject charges when YOLO detected zero defects.

## 5. CORS & Transport Considerations
- **CORS (`api_app.py` lines 458-464):** Uses explicit `allow_origins=_get_allowed_origins()` (defaults to `http://localhost:5173,http://127.0.0.1:5173`), `allow_credentials=False`, `allow_methods=["GET", "POST"]`, `allow_headers=["Content-Type"]`.
- **Advisory for public hosting:** Before public internet deployment beyond local demonstration, place FastAPI behind HTTPS reverse proxy (TLS termination), enable rate limiting (e.g., per-IP throttling on Gemini-triggering endpoints), and add authentication/RBAC if exposing appraiser review actions externally.
