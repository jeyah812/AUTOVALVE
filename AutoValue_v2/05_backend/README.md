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

The authentic checkpoint remains at its documented Colab Drive location and is
not present for local inference. Do not configure `models/best.pt`: that local
checkpoint is the rejected generic COCO artifact. Live YOLO inference and GPU
execution remain unverified until the authentic weights are provisioned in the
target runtime.
