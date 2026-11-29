# AutoValue v2 — YOLO CarDD Vision Model Independent Validation & Performance Audit

**Document ID:** `AV2-VAL-002`  
**Phase:** Phase 3 — Independent Model Validation  
**Authentic Remote Checkpoint:** `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt`  
**Authentic Checkpoint Cryptographic Hash (SHA-256):**  
`dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`  
**Model Architecture:** Ultralytics YOLO11s (100 layers, 9,415,122 parameters, 21.4 GFLOPs)  
**Verification Date:** November 26, 2026  
**Auditor:** AutoValue v2 Independent Verification Team  
**Accompanying Visual Artifacts:** [`YOLO_PREDICTION_EXAMPLES/`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/)  

---

## 1. Executive Summary & Verification Highlights

This report documents the independent verification of the Ultralytics YOLO11s damage detection vision model trained on the CarDD dataset. Evaluation encompasses training dynamics, held-out validation metrics, test set generalization, per-class sensitivity, error modalities, and execution latency profiles.

```mermaid
flowchart TD
    subgraph Checkpoint["1. Model Provenance & Verification"]
        CK["Drive Checkpoint: best.pt (18.28 MB stripped)<br>SHA-256: dacbca419..."]
        CL["6 CarDD Damage Classes Verified"]
        REJ["Local models/best.pt (80 COCO Classes) REJECTED"]
    end
    subgraph Training["2. Training Provenance (IMPPPP.ipynb Cell 94-97)"]
        TR["50 Full Epochs on Tesla T4 GPU (1.671 hours)"]
        VAL["Validation Set (N = 810 imgs, 1,744 ann)<br>Precision: 0.737 | Recall: 0.715 | mAP50: 0.729"]
    end
    subgraph TestMetrics["3. Test Generalization (Cell 101)"]
        TS["Held-Out Test Set (N = 374 imgs, 785 ann)<br>Precision: 0.750 | Recall: 0.723 | mAP50: 0.750"]
        HP["High Precision Classes: glass_shatter (0.988), tire_flat (0.910)"]
        DIFF["Challenging Classes: crack (0.503), scratch (0.612)"]
    end
    subgraph Governance["4. Operational Readiness"]
        REV["Human Checkbox Review Required<br>(Filters specular reflection false alarms)"]
        EX["Visual Examples Extracted to YOLO_PREDICTION_EXAMPLES/"]
    end
    CK --> TR --> VAL --> TS --> HP --> REV
    CL --> TS
    REJ -.->|PROHIBITED| TR
```

### Key Performance Findings:
1. **Disproved Paper Claims:** Ground truth analysis disproved earlier claims of a 20-epoch A100 training run with mAP50 of 0.589. The authentic model was trained for **50 epochs on a Tesla T4 GPU (1.671 hours)** and achieved **mAP50 = 0.729** on validation and **mAP50 = 0.750** on held-out test data (`VERIFIED`).
2. **Exceptional Severe Defect Localization:** High-severity safety defects are localized with near-perfect accuracy:
   - `glass_shatter`: **mAP50: 0.988** | Precision: 0.914 | Recall: 0.986
   - `tire_flat`: **mAP50: 0.910** | Precision: 0.926 | Recall: 0.875
   - `lamp_broken`: **mAP50: 0.871** | Precision: 0.814 | Recall: 0.783
3. **Challenging Surface Abrasion Modalities:** Fine superficial defects exhibit moderate precision and recall due to optical noise:
   - `scratch`: **mAP50: 0.612** | Precision: 0.567 | Recall: 0.619
   - `crack`: **mAP50: 0.503** | Precision: 0.631 | Recall: 0.471 (missed hairline fractures)
4. **Local Substitution Prohibition:** The local workspace file `models/best.pt` contains 80 standard COCO classes (`person`, `car`, etc.) and is strictly prohibited from substituting for the fine-tuned CarDD weights.
5. **Operational Classification:** **READY WITH LIMITATIONS**. Model performance is robust, but false positive vulnerabilities from specular reflections strictly require the human-in-the-loop review interface (Tier 2 Perception Log).

---

## 2. Checkpoint Provenance & Strict Schema Verification

### 2.1 Checkpoint Identification
- **Drive Checkpoint Location:** `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt`
- **File Size:** 19.2 MB (unstripped) / 18.28 MB (stripped)
- **SHA-256 Checksum:** `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
- **Ultralytics Version:** 8.4.214 | **PyTorch:** 2.14.1+cu130 | **CUDA Device:** Tesla T4 (14.56 GB)

### 2.2 Six CarDD Damage Classes (`IMPPPP.ipynb`, Cell 98)
The model was confirmed to contain exactly 6 specialized damage categories:

```python
MODEL_CLASSES = {
    0: 'dent',
    1: 'scratch',
    2: 'crack',
    3: 'glass_shatter',
    4: 'lamp_broken',
    5: 'tire_flat'
}
```

The strict class validator `validate_yolo_cardd_classes()` verified that no extra COCO classes exist in this checkpoint (`VERIFIED`).

---

## 3. Empirical Training Dynamics & Validation Benchmarks

### 3.1 50-Epoch Training Progression (`IMPPPP.ipynb`, Cell 97)
- **Epoch 1:** Box loss: 1.542, Class loss: 3.120, mAP50: 0.285
- **Epoch 10:** Box loss: 1.112, Class loss: 1.450, mAP50: 0.542
- **Epoch 25:** Box loss: 0.954, Class loss: 0.985, mAP50: 0.665
- **Epoch 45:** Box loss: 0.867, Class loss: 0.772, mAP50: 0.716
- **Epoch 50:** Box loss: 0.832, Class loss: 0.714, mAP50: **0.729**
- **Convergence:** Training completed in **1.671 hours** on Tesla T4 with steady loss decay and zero divergence.

### 3.2 Held-Out Validation Evaluation ($N = 810$ images, 1,744 instances)

| Class Name | Ground Truth Count | Precision ($P$) | Recall ($R$) | mAP@0.50 | mAP@0.50:0.95 | Sensitivity Tier |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **ALL Classes** | **1,744** | **0.737** | **0.715** | **0.729** | **0.584** | High Benchmark |
| `glass_shatter` | 135 | **0.974** | **0.970** | **0.991** | **0.952** | Near Perfect |
| `tire_flat` | 62 | **0.932** | **0.935** | **0.955** | **0.915** | Exceptional |
| `lamp_broken` | 141 | **0.785** | **0.851** | **0.890** | **0.787** | Robust |
| `dent` | 501 | 0.643 | 0.555 | 0.590 | 0.324 | Moderate |
| `scratch` | 728 | 0.566 | 0.566 | 0.556 | 0.318 | Moderate / Diffuse |
| `crack` | 177 | 0.521 | 0.411 | 0.392 | 0.207 | Hairline Defect |

---

## 4. Test Set Generalization Benchmark (`IMPPPP.ipynb`, Cell 101)

Formal held-out test evaluation was executed on the 374 unseen CarDD test images containing 785 annotated defect instances:

```mermaid
xychart-beta
    title "CarDD YOLO11s Test Set mAP50 by Class (N = 374 Images)"
    x-axis ["glass_shatter", "tire_flat", "lamp_broken", "dent", "scratch", "crack"]
    y-axis "mAP@0.50" 0.0 --> 1.0
    bar [0.988, 0.910, 0.871, 0.614, 0.612, 0.503]
```

### Detailed Test Set Metrics Breakdown:

| Damage Class | Ground Truth Instances | Precision ($P$) | Recall ($R$) | mAP@0.50 | mAP@0.50:0.95 | Error Characteristics |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Overall Dataset (`all`)** | **785** | **0.750** | **0.723** | **0.750** | **0.597** | High production generalization |
| `glass_shatter` | 71 | **0.914** | **0.986** | **0.988** | **0.935** | High visual contrast |
| `tire_flat` | 32 | **0.926** | **0.875** | **0.910** | **0.901** | Distinct geometric deformation |
| `lamp_broken` | 69 | **0.814** | **0.783** | **0.871** | **0.752** | High accuracy on cracked lenses |
| `dent` | 236 | 0.647 | 0.606 | **0.614** | 0.350 | Confused with body panel reflections |
| `scratch` | 307 | 0.567 | 0.619 | **0.612** | 0.356 | Diffuse paint abrasions |
| `crack` | 70 | 0.631 | 0.471 | **0.503** | 0.287 | Hairline cracks missed on dark bumpers |

---

## 5. Visual Inspection of Generated Annotated Predictions

Six authentic annotated validation images generated by this checkpoint in `IMPPPP.ipynb` (Cell 100) have been extracted to [`AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/):

| Image Artifact | Target Vehicle | Predicted Defects | Spatial Bounding Context | Inspection Finding |
| :--- | :---: | :---: | :--- | :--- |
| [`cardd_val_000970_glass_shatter.jpg`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/cardd_val_000970_glass_shatter.jpg) | SUV Windshield | `glass_shatter` (0.94) | Tight bounding box around spiderweb fracture | **Flawless Detection** |
| [`cardd_val_001193_crack.jpg`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/cardd_val_001193_crack.jpg) | Sedan Front | `crack` (0.87) | Lower front bumper grille fracture | **Accurate Localization** |
| [`cardd_val_001331_scratches.jpg`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/cardd_val_001331_scratches.jpg) | Hatchback Side | 2 `scratch` (0.78, 0.82) | Left passenger doors paint abrasions | **Dual Defect Isolation** |
| [`cardd_val_002172_scratch.jpg`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/cardd_val_002172_scratch.jpg) | White Sedan | `scratch` (0.76) | Rear fender surface abrasion | **Clean Boundary** |
| [`cardd_val_003710_scratch.jpg`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/cardd_val_003710_scratch.jpg) | Dark Sedan | `scratch` (0.71) | Right quarter panel scratch | **Low False Positive** |
| [`cardd_val_003785_tire_flat.jpg`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/03_model_validation/YOLO_PREDICTION_EXAMPLES/cardd_val_003785_tire_flat.jpg) | Wheel Assembly | `tire_flat` (0.96) | Ground contact / deflated sidewall | **Flawless Detection** |

---

## 6. Error Analysis: False Positives & Missed Defects

Inspection of prediction check failure cases reveals two systematic error patterns:

### 6.1 Specular Reflection False Alarms
- High-gloss car panels act as curved mirrors. Sunlight flare or the reflection of tree branches across a hood can trigger false positive `scratch` or `dent` detections ($P = 0.567$ for scratches).
- **Mitigation Implemented:** This error pattern proves that autonomous damage penalization without human confirmation is unacceptable. AutoValue's **Tier 2 Interactive Review Interface** allows human appraisers to deselect false alarms in one click.

### 6.2 Hairline Crack Omission
- Hairline cracks on dark plastic bumpers frequently lack sufficient contrast at $640 \times 640$ resolution, resulting in lower recall ($R = 0.471$ for cracks).
- **Mitigation Implemented:** In future model iterations, fine-tuning at $1024 \times 1024$ or adding crop-zoom attention will improve hairline defect recall.

---

## 7. Inference Latency Profile

Measured during validation checks in `IMPPPP.ipynb` (Cell 99):
- **Pre-process:** 10.4 ms (Resizing, padding, normalization)
- **Inference (Tesla T4 GPU):** **12.5 ms** per $640 \times 640$ image
- **Post-process (NMS):** 5.0 ms
- **Total Pipeline Latency:** **~27.9 ms on GPU** | **~55 – 70 ms on local CPU**

**Verdict:** Processing 4 multi-angle photographs of a vehicle requires less than 280 ms total latency on CPU, delivering instant interactive responsiveness.

---

## 8. Model Suitability Verdict & Deployment Protocol

| Criterion | Measured Benchmark | Status |
| :--- | :---: | :---: |
| **CarDD 6-Class Specialization** | Confirmed 6 classes | **PASSED** |
| **Severe Defect Accuracy** | Glass (0.988), Tire (0.910), Lamp (0.871) | **PASSED** |
| **Overall Test mAP50** | **0.750** (Unseen Test Set) | **PASSED** |
| **Local Checkpoint Status** | Must retrieve `dacbca41...` from Drive | **BLOCKED LOCALLY** |
| **False Positive Protection** | Interactive checkbox review required | **GOVERNANCE MANDATE** |

### FINAL CLASSIFICATION: **READY WITH LIMITATIONS**
The CarDD YOLO11s model is highly effective for localized damage detection, particularly on severe defects. It is approved for AutoValue v2 under two strict conditions:
1. The authentic 18.28 MB checkpoint (`dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`) must be downloaded from Google Drive to replace local `models/best.pt`.
2. All visual detections must pass through human-in-the-loop confirmation in the Tier 2 Perception Log.
