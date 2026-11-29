# YOLO Real Inference Verification Report

**Status:** **COLAB SMOKE TEST & 20-IMAGE SAMPLE VERIFIED** — Production adapter + service verified with authentic weights on Colab Tesla T4 (`phase7a_adapter_smoke_test.json`); 20-image sample evaluation preserved separately; Local CPU remains unverified without local weights  
**Gate 7A:** **COMPLETED** (all Phase 7A verification criteria satisfied; distinct from full model evaluation and production deployment)  

---

## 1. Production Adapter & Service Integration Smoke Test (`AutoValue_India/Phase_7A_Live_Verification/phase7a_adapter_smoke_test.json`)

Following the `yolo_inference_adapter.py` SHA-256 metadata fix (verified by 163/163 local backend tests), the actual production `UltralyticsYoloAdapter` and `DamageDetectionService` executed end-to-end on **NVIDIA Tesla T4 (`cuda:0`)** in Google Colab using the authentic Google Drive checkpoint:

- **Evidence File (Google Drive):** `AutoValue_India/Phase_7A_Live_Verification/phase7a_adapter_smoke_test.json` *(remote Drive artifact; not mirrored locally)*
- **Authentic Checkpoint SHA-256:** `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Model Identifier:** `cardd-yolo11s:sha256:dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Device:** `NVIDIA Tesla T4` (`cuda:0`)
- **Images Processed Through `DamageDetectionService`:** `2`
- **Batch Status:** `CANDIDATE_DEFECTS_DETECTED`
- **Detections Returned:** `3` (normalized bounding boxes, all `PENDING_REVIEW`, six-class CarDD taxonomy verified, pricing/repair fields absent, zero-detection interpretation safeguard verified):
  - `000012.jpg`: `tire_flat`, confidence `0.899782`
  - `000015.jpg`: `scratch`, confidence `0.714739`
  - `000015.jpg`: `scratch`, confidence `0.342666`
- **Timing Observation:** Image 1 reported ~`8503 ms` (cold-start/warm-up measurement; **not** steady-state latency); Image 2 reported ~`20 ms`.
- **Distinction:** This 2-image run is an **integration smoke test** of the production Python adapter/service, distinct from the 20-image sample evaluation (Section 2) and historical 374-image `test2017` evaluation (`mAP50 = 0.750`). It does not represent full dataset validation or production deployment.

---

## 2. Fresh Colab GPU Live Verification — 20-Image Sample Evaluation (`AutoValue_India/Phase_7A_Live_Verification/`)

A fresh live inference run succeeded on **NVIDIA Tesla T4** in Google Colab with Google Drive mounted. Verification artifacts are stored in Google Drive at `AutoValue_India/Phase_7A_Live_Verification/`:

- `inference_results.json`
- `inference_results.csv`
- `inference_summary.json`
- `sample_ground_truth_evaluation.json`
- `annotated/` (20 annotated prediction images)
- `contact_sheet.jpg`

### Verified Run Metadata & Limited Sample-Level Evaluation Metrics

- **Authentic Checkpoint SHA-256:** `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Device:** `NVIDIA Tesla T4`
- **Images Processed:** `20` (limited sample-level evaluation on sorted subset)
- **Total Detections:** `42`
- **Measured Wall-Clock Prediction-Call Latency (Mean):** `1749.28 ms` *(measured wall-clock prediction-call timing including I/O, decoding, wrapper/warmup overhead — not pure GPU forward-pass inference latency)*
- **IoU Evaluation Threshold:** `0.50`
- **Sample Confusion Counts:** `TP = 29`, `FP = 13`, `FN = 19`
- **Overall Sample Metrics:** Precision `0.6905`, Recall `0.6042`, F1-score `0.6444`

### Class-Wise Sample Breakdown (`IoU = 0.50`, 20 Images)

| Class | Precision | Recall | F1-score |
| :--- | :---: | :---: | :---: |
| `dent` | `0.6471` | `0.7857` | `0.7097` |
| `scratch` | `0.4286` | `0.2727` | `0.3333` |
| `crack` | `0.6000` | `0.4286` | `0.5000` |
| `glass_shatter` | `0.8750` | `1.0000` | `0.9333` |
| `lamp_broken` | `1.0000` | `0.5000` | `0.6667` |
| `tire_flat` | `1.0000` | `0.6667` | `0.8000` |

### Scope & Limitations (Limited Sample-Level Evaluation vs Full Test-Set mAP50)

1. **Not Full Test-Set Validation (`mAP50`):** The metrics above represent a **limited sample-level evaluation** (`IoU = 0.50` fixed operating point) on 20 images, **not** a full test-set `mAP50` evaluation (historically `mAP50 = 0.750`, `mAP50-95 = 0.597` across all **374 unseen `test2017` images / 785 defect instances** in `instances_test2017.json`, `IMPPPP.ipynb` Cell 101).
2. **Sorted 20-Image Sample:** Evaluating the first 20 sorted images introduces selection and class-balance bias.
3. **Small Sample Size:** High variance per class (especially low-count defect categories).
4. **Weak `scratch` and `crack` Recall:** `scratch` (`R = 0.2727`) and `crack` (`R = 0.4286`) miss a majority of ground-truth instances in the sample, confirming that YOLO outputs cannot establish an undamaged vehicle and require human appraiser review.
5. **Measured Wall-Clock Prediction-Call Latency (`1749.28 ms` mean):** Reflects full wall-clock call overhead in Colab (warmup, Drive I/O, image decoding, wrapper overhead) rather than pure GPU forward-pass inference latency (`9.5 ms` pure GPU inference recorded in `IMPPPP.ipynb` Cell 101).
6. **Local Environment Unchanged:** Locally, `AutoValue_India/Phase_7A_Live_Verification/` and the authentic `best.pt` remain in Google Drive (not synced locally), and the workstation remains CPU-only (`models/best.pt` stays rejected generic COCO weights).

---

## 3. Historical Prior Attempt (Preserved Record — Superseded)

The earlier pre-mount attempt failed before inference started:

## Checkpoint verification

The required checkpoint path was checked in the active Colab runtime:

`/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt`

The active runtime raised `FileNotFoundError` because Google Drive was not mounted. A Drive mount was attempted and the notebook's permission prompt was accepted, but the mount remained waiting for an OAuth reply. The cell was interrupted after 1 minute 29 seconds; its traceback ended in Colab's `read_reply_from_input` wait.

The expected SHA-256 is `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`. No bytes were accessible in this run, so no current-run hash was calculated or verified. The historical Phase 5 notebook output showing this hash is not treated as evidence for this verification run.

## Model, device, and dataset

- Model loading: **not attempted**; no checkpoint was accessible.
- Six-class taxonomy verification: **not performed in this run**.
- Device: **not verified for this run**. Colab refused a new T4 connection because of usage limits. No inference ran on either GPU or CPU.
- Evaluation split and image paths: **not enumerated**; no eligible images were processed.
- Images processed: **0**. Detection count and latency statistics: **N/A**, not zero-detection results.
- Inference errors: none; inference did not start. The execution blockers were checkpoint-path `FileNotFoundError`, stalled Drive OAuth handoff, and Colab GPU usage limits.

The stored Phase 5 sample is excluded: it included `prediction_checks/validation_samples` images and the prohibited `labels.jpg` and `train_batch0.jpg` diagnostics. It is not a valid cohort for this request.

## Output artifacts

No `inference_results.csv`, `inference_results.json`, `inference_summary.json`, or annotated prediction images were generated. No predictions or latency values are supplied because none were produced.

## Phase 7A integration check

The local integration files were inspected:

- The adapter verifies the pinned SHA-256 before model loading, rejects mismatches, and checks the exact class mapping after loading.
- The service checks backend model identity and taxonomy, preserves per-image/view records without cross-view deduplication, and emits detections with `PENDING_REVIEW`.
- The batch distinguishes no input from zero detections and explicitly states that zero detections do not establish that a vehicle is undamaged.
- The detection path contains no repair-cost or CatBoost pricing integration.
- The automated tests use a fake backend; they do not prove that the authentic checkpoint loads or that live predictions match the schema.

## Automated tests

Command: `python -m pytest AutoValue_v2\05_backend\tests\test_damage_perception.py -q`  
Result: **19 passed**, with one existing `PytestRemovedIn10Warning`.

## Limitations and next requirement

This is an operational blocker report, not a successful inference verification or model-accuracy evaluation. To resume, the Colab runtime must complete an authorized Drive mount (or an equivalent authenticated environment must make the exact checkpoint and eligible validation/test images available). The run must then restart with the strict hash check before loading, verify the six classes, and record actual inference outputs. Gate 7A remains pending.
