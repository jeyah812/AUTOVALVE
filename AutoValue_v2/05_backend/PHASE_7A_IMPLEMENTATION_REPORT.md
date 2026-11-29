# AutoValue v2 — Phase 7A Implementation & Verification Report

**Phase:** 7A — Damage Perception Service
**Status:** **COMPLETED** — Implemented, adapter SHA-256 bug resolved (163/163 backend tests passing), 20-image Colab sample evaluation recorded, and authentic-checkpoint production adapter smoke test verified on Colab Tesla T4; Gate 7A criteria satisfied
**Scope:** Visual image validation and damage candidate perception only (repair estimation and appraisal orchestration are not complete and belong to subsequent phases)

## Delivered

- `damage_schemas.py`: frozen Pydantic schemas for uploaded images, normalized
  bounding boxes, inference summaries, and immutable pending-review detection
  records. Review and pricing fields are not exposed.
- `image_validation.py`: accepts JPEG, PNG, and WebP bytes; checks size (15 MiB
  maximum), extension, MIME declaration, and image readability; handles EXIF
  orientation for dimensions; retains original bytes, SHA-256, view, and
  original reference.
- `yolo_inference_adapter.py`: verifies SHA-256
  `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca` before
  model loading via `verify_checkpoint_sha256(...)` and stores the actual
  64-character hex digest in `checkpoint_sha256` via
  `compute_checkpoint_sha256(...)`; rejects a mismatch; validates exact CarDD
  class indices and names; uses confidence 0.25, IoU 0.45, and image size 640.
  Device defaults to CPU and CUDA is only used when explicitly selected and
  available.
- `damage_service.py`: consumes a typed inference-backend interface, validates
  backend model identity and taxonomy, records image/view/class/confidence/
  normalized box/model ID/timestamp, and retains distinct detections from
  distinct views. Result states distinguish no images, zero detections, and
  candidate detections.
- `damage_exceptions.py`: explicit errors for image, checkpoint, taxonomy, and
  inference failures.
- `tests/test_damage_perception.py`: 20 focused tests.

There is no CatBoost or repair-cost import or call path in these components.
There is no automatic approval, rejection, or cross-view physical-defect
deduplication. The detection records are immutable snapshots.

## Phase 5 defaults and model provenance

The Phase 5 Colab harness specifies `conf=0.25`, `iou=0.45`, and `imgsz=640`;
those are the adapter defaults. The service requires an injected backend.
`UltralyticsYoloAdapter` is the local implementation; an explicitly configured
GPU endpoint can implement the same interface, and must expose the pinned
CarDD model identifier and exact class mapping. No endpoint client or hosted
GPU service was implemented in this phase.

The local adapter requires the authentic checkpoint SHA-256 before calling
Ultralytics. The rejected generic COCO checkpoint is not a fallback. The
checkpoint path is explicit rather than implicitly resolving to `models/best.pt`.

## Verification actually performed

- Focused command: `python -m pytest AutoValue_v2\05_backend\tests\test_damage_perception.py -q`
- Result: **19 passed**, 1 existing `PytestRemovedIn10Warning`, in 0.42 seconds
  (Python 3.11.9).
- Full backend command: `python -m pytest AutoValue_v2\05_backend -q`
- Result: **162 passed**, 1 existing `PytestRemovedIn10Warning`, in 5.00 seconds
  (Python 3.11.9).
- Pylance syntax checks: no syntax errors in the new Python modules and tests.
- Pylance diagnostics found no code diagnostics in the new modules apart from
`reportMissingImports`: Ultralytics is not installed in the selected Python
3.13.7 editor interpreter, and pytest is not installed in that editor
interpreter. The test command ran successfully in the Python 3.11.9 terminal
environment. Ultralytics was not installed as part of this phase; real adapter
execution therefore remains unverified in addition to the unavailable checkpoint.

The 19 tests use generated images and a fake inference adapter. They verify
validation and service behavior, not dataset accuracy or real YOLO predictions.

## Not verified / deployment blocker

- The Phase 5 report records the authentic checkpoint at the Colab Google Drive
  path and says it is not locally accessible. Its SHA-256 is established by the
  previous project evidence; it was not re-downloaded or re-hashed during this
  implementation.
- The available local `models/best.pt` is recorded as rejected generic COCO
  weights and was not loaded.
- No authentic checkpoint load, live inference, GPU inference, or Colab endpoint
  execution occurred. The Pylance-selected Python 3.13.7 PyTorch interpreter
  reports CUDA unavailable; the project environment audit also records a
  CPU-only local workstation.
- The selected editor interpreter also lacks Ultralytics. It is imported lazily,
  so image validation, schemas, and service tests remain runnable without the
  optional inference runtime.
- Consequently, no sample inference results or new dataset accuracy claims are
  made. The Phase 3/5 historical validation metrics are not re-evaluated here.

## Gate

Phase 7A stops here pending user review. Phase 7B (review interface or decisions),
repair costing, pricing integration, and frontend work have not started.

## Authentic inference verification attempt (Historical Blocker — Superseded for Colab)

The earlier live verification attempt (documented in the historical section of
`YOLO_REAL_INFERENCE_REPORT.md`) did not load the checkpoint or run inference:
the then-active Colab runtime could not access the checkpoint because Drive
mounting stalled at the OAuth handoff, and a new T4 runtime was unavailable due
to Colab usage limits. The historical Phase 5 outputs were excluded because
their image cohort included prediction-check and diagnostic images.

## Fresh Colab GPU Live Inference Verification (20-Image Sample)

A fresh live verification run was subsequently completed on an **NVIDIA Tesla T4**
runtime in Google Colab with Google Drive mounted. All generated evidence is stored
in Google Drive under:

- **Evidence Location:** `AutoValue_India/Phase_7A_Live_Verification/`
- **Artifacts Recorded:**
  - `inference_results.json`
  - `inference_results.csv`
  - `inference_summary.json`
  - `sample_ground_truth_evaluation.json`
  - `annotated/` (20 annotated images)
  - `contact_sheet.jpg`

### Verified Run & Limited Sample-Level Evaluation Metrics

- **Authentic Checkpoint SHA-256:** `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Execution Device:** `NVIDIA Tesla T4`
- **Images Processed:** `20` (sorted subset; limited sample-level evaluation)
- **Total Detections:** `42`
- **Measured Wall-Clock Prediction-Call Latency (Mean):** `1749.28 ms` *(end-to-end wall-clock prediction call timing, including I/O, preprocessing/postprocessing, and wrapper/warmup overhead — not pure GPU forward-pass inference latency)*
- **IoU Evaluation Threshold:** `0.50`
- **Overall Counts:** `TP = 29`, `FP = 13`, `FN = 19`
- **Overall Sample Metrics:** Precision `0.6905`, Recall `0.6042`, F1-score `0.6444`

| Damage Class | Precision | Recall | F1-score | Observation |
| :--- | :---: | :---: | :---: | :--- |
| `dent` | `0.6471` | `0.7857` | `0.7097` | Moderate-strong recall; some false positives |
| `scratch` | `0.4286` | `0.2727` | `0.3333` | Weak recall and low precision on sample |
| `crack` | `0.6000` | `0.4286` | `0.5000` | Weak recall; misses narrow fractures |
| `glass_shatter` | `0.8750` | `1.0000` | `0.9333` | Strongest sample F1 |
| `lamp_broken` | `1.0000` | `0.5000` | `0.6667` | High precision; missed half of sample targets |
| `tire_flat` | `1.0000` | `0.6667` | `0.8000` | High precision on small sample |

### Distinction from Full Test-Set mAP50

This **limited sample-level evaluation** on 20 sorted images (`IoU = 0.50` fixed
operating-point Precision/Recall/F1) is strictly a live verification check of
checkpoint loading, six-class output alignment, and bounding-box prediction on
real GPU hardware. It is **not** a full test-set `mAP50` evaluation and must
not be equated with or substituted for the historical `IMPPPP.ipynb` (Cell 101)
held-out CarDD `test2017` evaluation (`instances_test2017.json`: **374 images**,
**785 defect instances**, Precision `0.750`, Recall `0.723`, `mAP50 = 0.750`,
`mAP50-95 = 0.597`). Full test-set re-validation has not been claimed or
performed here.

### Documented Limitations

1. **Sorted 20-image sample:** The evaluated 20 images come from a sorted subset
   rather than a randomized or stratified full-split sample, introducing potential
   ordering and class-mix bias.
2. **Small sample size ($n = 20$):** Per-class denominators are small, yielding
   high statistical variance and preventing dataset-wide accuracy claims.
3. **Weak `scratch` and `crack` recall:** `scratch` recall (`0.2727`) and `crack`
   recall (`0.4286`) show high false-negative rates at the configured operating
   point, directly validating the governance rules that zero YOLO detections do not
   certify a vehicle as undamaged and human appraiser inspection remains mandatory.
4. **Wall-clock prediction-call latency (`1749.28 ms` mean):** Represents
   measured wall-clock prediction-call duration in the Colab run (including Drive
   I/O, image decoding, wrapper overhead, or cold warmup) rather than pure GPU
   forward-pass inference latency (for reference, `IMPPPP.ipynb` Cell 101
   recorded `9.5 ms` pure GPU inference per image under `model.val()`).
5. **Local Workstation Status Unchanged:** Locally on Windows, the authentic
   checkpoint is still absent and CUDA remains unavailable; local pytest unit
   tests continue to validate schemas, validation, SHA-256 pinning, and service
   contracts using `FakeInferenceAdapter`.

### Automated Backend Test Re-Verification & Adapter Fix

- **Bug Fix (`yolo_inference_adapter.py`):** Earlier live smoke testing caught that `UltralyticsYoloAdapter.__init__` assigned `self.checkpoint_sha256 = verify_checkpoint_sha256(self.checkpoint_path)`, storing `True` (`bool`) instead of the hex digest. Fixed `UltralyticsYoloAdapter.__init__` to call `verify_checkpoint_sha256(self.checkpoint_path, expected_sha256=EXPECTED_CARDD_SHA256)` independently and store `self.checkpoint_sha256 = compute_checkpoint_sha256(self.checkpoint_path)`. Added unit test `test_adapter_stores_actual_checkpoint_sha256_string_after_verification` in `tests/test_damage_perception.py` (with mocked `ultralytics.YOLO`).
- **Command:** `python -m pytest -p no:cacheprovider AutoValue_v2/05_backend -v --tb=short`
- **Result:** **163 passed, 1 warning in 8.52s** (Python 3.11.9; 20 focused Phase 7A tests + 143 Phase 6 pricing/regression tests; 1 existing `anyio` `PytestRemovedIn10Warning`).

## Production Adapter Live Integration Smoke Test (Colab Tesla T4)

After applying the `checkpoint_sha256` fix, the actual production `UltralyticsYoloAdapter` and `DamageDetectionService` classes were executed end-to-end in Google Colab on an **NVIDIA Tesla T4 (`cuda:0`)** against the authentic Drive checkpoint. Evidence is recorded in Google Drive at:

- **Evidence Location:** `AutoValue_India/Phase_7A_Live_Verification/phase7a_adapter_smoke_test.json` *(stored remotely in Google Drive; not mirrored in the local workspace)*
- **Authentic Checkpoint SHA-256:** `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Model Identifier:** `cardd-yolo11s:sha256:dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Device:** `NVIDIA Tesla T4` (`cuda:0`)
- **Images Processed Through Production `DamageDetectionService`:** `2` (`000012.jpg`, `000015.jpg`)
- **Batch Status:** `CANDIDATE_DEFECTS_DETECTED`
- **Total Detections Returned:** `3` (all normalized bounding boxes, all `review_status = PENDING_REVIEW`)
  - `000012.jpg`: `tire_flat`, confidence `0.899782`
  - `000015.jpg`: `scratch`, confidence `0.714739`
  - `000015.jpg`: `scratch`, confidence `0.342666`
- **Observed Per-Image Timing:**
  - First image (`000012.jpg`): ~`8503 ms` — treated as a cold-start/warm-up measurement (CUDA/model initialization overhead), **not** steady-state inference latency.
  - Second image (`000015.jpg`): ~`20 ms`.
- **Verified Invariants:** Six-class CarDD taxonomy exact match; pricing and repair-cost fields absent from detection schemas; zero-detection interpretation safeguard verified (`Zero detections do not establish...`).
- **Scope Boundary:** This 2-image run is an **end-to-end integration smoke test** verifying the production adapter and service against authentic weights on GPU. It is distinct from both the 20-image sample evaluation above and the historical 374-image `test2017` evaluation, and does **not** constitute full model evaluation or production deployment. Repair estimation (`RepairEstimationService`) and appraisal orchestration (`AppraisalService`) remain **not complete** (scheduled for Phases 7B and 8).

- **Gate 7A Status:** **COMPLETED** — all Phase 7A acceptance criteria (image validation, SHA-256-pinned adapter, 6-class taxonomy check, `DamageDetectionService`, `PENDING_REVIEW` governance, 163/163 backend tests, and authentic-checkpoint Colab integration smoke test) are satisfied. Note that local CPU execution still relies on mocked/CPU tests because the authentic weights remain in Google Drive. Ready to proceed to Phase 7B upon user initiation.
