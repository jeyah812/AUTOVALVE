# Model Evaluation Report — Local CPU Sample Run vs Historical CarDD Benchmarks

**Scope Disclosure:** Locally, the CarDD `test2017` archive (`374` images / `instances_test2017.json`) is stored in remote Google Drive and is **not** present on the local filesystem. Therefore, **all 9 unique vehicle images available in the workspace** were evaluated locally on CPU using the authentic `models/cardd_best.pt` checkpoint. **Precision, recall, F1, and mAP are NOT computed for this 9-image local run** because no local ground-truth bounding-box JSON labels exist.

---

## 1. Strict Evidence Separation

| Evidence Tier | Image Count | Environment | Ground Truth Labels? | Metrics Reported |
| :--- | :---: | :--- | :---: | :--- |
| **1. Historical Full CarDD Test2017** (`IMPPPP.ipynb` Cell 101) | 374 (`785` instances) | Colab Tesla T4 GPU | Yes (`instances_test2017.json`) | `P=0.750`, `R=0.723`, `mAP50=0.750`, `mAP50-95=0.597`, pure GPU `9.5 ms` |
| **2. Historical Colab 20-Image Sample** (`YOLO_REAL_INFERENCE_REPORT.md`) | 20 (sorted Drive subset) | Colab Tesla T4 GPU | Yes (IoU 0.50 audit) | `TP=29, FP=13, FN=19`, `P=0.6905`, `R=0.6042`, `F1=0.6444` |
| **3. New Local CPU Sample Run (This Report)** | **9** unique local JPGs | Local CPU (`PyTorch 2.15.0+cpu`) | **No** | Predictions, class & confidence distributions, latency, visual caveats only |
| **4. Backend Software Test Suite** (`TEST_EXECUTION_REPORT.md`) | `274` pytest items | Local CPU + `TestClient` | N/A (software invariants) | `274 passed, 0 failed, 0 skipped` |

---

## 2. Live CPU Evaluation Summary (9 Unique Local Images, `conf=0.25`, `iou=0.45`, `imgsz=640`)

Raw per-image records: [per_image_predictions.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/yolo_evaluation/per_image_predictions.csv)  
Raw latency log: [inference_latency.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/yolo_evaluation/inference_latency.csv)  
Annotated JPEG outputs: `yolo_evaluation/annotated_images/` (`9` files rendered from CPU inference)

- **Total Unique Images Evaluated:** `9` (`3` unannotated multi-angle car images + `6` pre-annotated validation example images)
- **Images With Detections (`CANDIDATE_DEFECTS_DETECTED`):** `6`
- **Images With Zero Detections (`ZERO_DETECTIONS_LOGGED`):** `3` (`sample_car_view3.jpg`, `cardd_val_002172_scratch.jpg`, `cardd_val_003710_scratch.jpg`)
- **Total Candidate Detections Logged:** `7` (100% emitted with `review_status = PENDING_REVIEW`)

### Class & Confidence Distribution ([class_distribution.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/yolo_evaluation/class_distribution.csv))

| CarDD Class | Detections | Mean Confidence | Min Confidence | Max Confidence |
| :--- | :---: | :---: | :---: | :---: |
| `dent` | 3 | 0.3812 | 0.2738 | 0.5038 |
| `scratch` | 2 | 0.8395 | 0.8391 | 0.8400 |
| `glass_shatter` | 1 | 0.9532 | 0.9532 | 0.9532 |
| `tire_flat` | 1 | 0.9483 | 0.9483 | 0.9483 |
| `crack` | 0 | — | — | — |
| `lamp_broken` | 0 | — | — | — |

### CPU Inference Latency
- **First Image Cold-Start / Warmup (`sample_car_view1.jpg`):** `6283.20 ms`
- **Steady-State CPU Latency (Images 2–9):** Min `156.15 ms`, Max `287.50 ms`, Mean **`202.11 ms`** per frame (`640×640` letterbox on Ryzen 5 5600H CPU).

---

## 3. Observed Failure Cases & Dataset Caveats

1. **Pre-Annotated Pixel Artifacts (`YOLO_PREDICTION_EXAMPLES/cardd_val_*.jpg`):** All 6 validation example images already have colored bounding boxes and label text burned onto the pixel image from earlier Phase 3 plotting. Evaluating YOLO on pre-annotated images is not equivalent to evaluating clean CarDD `test2017` photographs.
2. **Swapped Historical Example Filenames (`cardd_val_000970_glass_shatter.jpg` & `cardd_val_003785_tire_flat.jpg`):** Visual inspection confirmed `cardd_val_000970_glass_shatter.jpg` depicts a **flat tire**, and the CPU run accurately detected `tire_flat (0.9483)`. Conversely, `cardd_val_003785_tire_flat.jpg` depicts a **shattered rear windshield**, and the CPU run accurately detected `glass_shatter (0.9532)`.
3. **Zero-Detection Missed Fine Scratches/Cracks:** `cardd_val_002172_scratch.jpg` and `cardd_val_003710_scratch.jpg` logged `ZERO_DETECTIONS_LOGGED` at `conf=0.25`, consistent with historical weak-class `scratch`/`crack` recall and reinforcing why human defect review and manual entry remain mandatory.
4. **Low-Confidence False-Candidate Risk on Clean Views:** Clean sample images `sample_car_view1.jpg` (`dent @ 0.2738`) and `sample_car_view2.jpg` (`dent @ 0.3659`) produced low-confidence `dent` candidates near threshold (`0.25`), illustrating the necessity of the `REJECTED` + `audit_reason` human review control.
