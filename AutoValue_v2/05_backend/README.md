# AutoValue v2 — Backend

## Phase 6: Base pricing

`schemas.py`, `model_loader.py`, and `pricing_service.py` implement the CatBoost
base-price path. The damage perception modules below are isolated from this
pricing path.

## Phase 7A: Damage perception

- `damage_schemas.py` defines image, inference, and immutable pending-review
  detection records.
- `image_validation.py` validates JPEG, PNG, and WebP uploads (maximum 15 MiB),
  verifies readability, and retains the original bytes and reference.
- `yolo_inference_adapter.py` verifies the CarDD checkpoint SHA-256 before
  loading, checks the exact six-class taxonomy, and applies the Phase 5 defaults
  (confidence 0.25, IoU 0.45, image size 640). Local inference defaults to CPU;
  CUDA must be explicitly selected.
- `damage_service.py` accepts a `DamageInferenceAdapter`, preserving a narrow
  interface for a future configured GPU endpoint. The adapter must expose the
  pinned CarDD model identifier and class mapping. Every detection remains
  `PENDING_REVIEW`; detections are not connected to price adjustments.
- `tests/test_damage_perception.py` covers ingestion, provenance, taxonomy,
  checkpoint integrity, bounding boxes, multiple views, empty results, review
  governance, and inference failures.

## Phase 8–10: Fresh Clone Model Setup & Runtime Guide

1. **Required model artifacts (`models/` at repository root):**
   - `models/catboost_price_model.pkl` — expected SHA-256: `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`
   - `models/cardd_best.pt` — expected SHA-256: `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
   - Do **not** configure `models/best.pt` or `models/yolo11s.pt` as CarDD weights: both are generic COCO artifacts and will fail SHA-256 checkpoint verification cleanly.

2. **Environment setup:**
   Copy `.env.example` to `.env` at the repository root and set:
   - `GEMINI_API_KEY=<your-google-ai-studio-key>` (never commit `.env`)
   - `GEMINI_MODEL_ID=gemini-3.8-flash`
   - `AUTOVALUE_CARDD_CHECKPOINT_PATH=models/cardd_best.pt`
   - `AUTOVALUE_CARDD_DEVICE=cpu` (or `cuda:0` when CUDA GPU is available)

3. **Install pinned dependencies, run backend & tests from repository root or `AutoValue_v2/05_backend`:**
   ```bash
   pip install -r AutoValue_v2/05_backend/requirements.txt
   uvicorn api_app:app --app-dir AutoValue_v2/05_backend --host 127.0.0.1 --port 8000
   python -m pytest AutoValue_v2/05_backend/tests -v --tb=short
   ```

4. **Upload & session limits:**
   - Per-file limit: 15 MiB (`image/jpeg`, `image/png`, `image/webp`)
   - Per-request limits: up to 12 images and 60 MiB total streamed payload (HTTP `413` on exceedance)
   - Session state (`AppraisalService` and `AiOnlyAppraisalService`) is in-memory per single worker process and resets on restart.
