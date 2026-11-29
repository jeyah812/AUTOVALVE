# AutoValue v2 — Car Damage Detection Research History

**Document ID:** `AV2-EVID-003`  
**Topic:** Reconstructed Research History, YOLO11s Model Architecture, Training Dynamics, Class Validation & Duplicate Detection  
**Primary Evidence Sources:**  
- `IMPPPP.ipynb` (Cells 73–104, 147–150)
- `AutoValue_Demo.ipynb` (Cells 3, 4, 6)
- `AutoValue_Truthful_Verification_and_Artifact_Audit_Report.md`
**Verification Date:** November 26, 2026  
**Status:** COMPLETE & AUDITED  

---

## 1. Executive Summary & Perception Architecture

Perception in AutoValue is responsible for autonomous visual defect localization and categorization across multi-angle photographs of pre-owned vehicles. Using the public **CarDD (Car Damage Dataset)**, the research team trained an **Ultralytics YOLO11s** object detection model targeting 6 physical damage classes.

```mermaid
flowchart LR
    subgraph Ingestion["1. Multi-View Ingestion"]
        V1["Front (0°)"]
        V2["Side-L (90°)"]
        V3["Rear (180°)"]
        V4["Side-R (270°)"]
    end
    subgraph Perception["2. YOLO11s Inference"]
        MD["YOLO11s CarDD Engine"]
        NMS["Class-Specific NMS"]
    end
    subgraph PostProc["3. Quality & Governance"]
        DUP["Duplicate Candidate Detector<br>(IoU >= 0.35, Aspect Match)"]
        REV["Human-in-the-Loop Review<br>(Confirm / Reject / Discard)"]
    end
    Ingestion --> MD --> NMS --> DUP --> REV
```

### Key Performance Findings:
- **Baseline Training:** 20 epochs on NVIDIA A100 GPU completed in 9.1 minutes.
- **Overall Validation Accuracy:**
  - **Precision:** 0.655
  - **Recall:** 0.542
  - **mAP50:** **0.589**
  - **mAP50-95:** **0.384**
- **Strongest Detection Class:** `glass shatter` (mAP50: **0.741**) due to high optical contrast and shattered spiderweb patterns.
- **Most Challenging Classes:** `scratch` (mAP50: **0.518**) and `crack` (mAP50: **0.513**) due to fine linear features and specular reflection interference.
- **Critical Checkpoint Caveat:** The authentic CarDD model checkpoint resides in Google Drive. The local workspace `models/best.pt` contains 80 standard COCO classes and is strictly rejected by the validator.

---

## 2. CarDD Dataset Provenance & Structure

### 2.1 Dataset Ingestion (`IMPPPP.ipynb`, Cells 73–75)
The **CarDD (Car Damage Dataset)** is an academic benchmark specifically created for vehicle damage localization:
- **Archive File:** `CarDD_release.zip`
- **Compressed Size:** **5.63 GB** (6,052,192,841 bytes)
- **Total Files in Archive:** **16,026 files**
- **Data Integrity:** Fully audited with zero ZIP corruptions (`IMPPPP.ipynb`, Cell 74).

### 2.2 Split Breakdown & Ground Truth Instances
CarDD provides official COCO-formatted JSON annotations partitioned into standard Train, Validation, and Test splits:

| Split | Image Count | Total Defect Annotations | Images with Detections | Mean Annotations / Image |
| :--- | :---: | :---: | :---: | :---: |
| **Train** | 2,816 | 6,211 | 2,816 | 2.21 |
| **Validation** | 556 | 1,228 | 556 | 2.21 |
| **Test** | 641 | 1,418 | 641 | 2.21 |
| **Total** | **4,013** | **8,857** | **4,013** | **2.21** |

### 2.3 Six Canonical CarDD Classes
The dataset is annotated with exactly 6 mutually exclusive damage categories:

| Class ID | Class Name | Train Instances | Val Instances | Frequency Share | Physical Characterization |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | `dent` | 1,806 | 358 | 29.1% | Large plastic/metal surface depression |
| **2** | `scratch` | 2,560 | 506 | 41.2% | Surface abrasion, clearcoat/paint rupture |
| **3** | `crack` | 651 | 129 | 10.5% | Structural fracture in plastic bumper/grille |
| **4** | `glass shatter` | 282 | 56 | 4.5% | Spiderweb fracture or penetration of windshield/windows |
| **5** | `lamp broken` | 687 | 136 | 11.1% | Broken lens or housing on headlight/taillight |
| **6** | `tire flat` | 225 | 43 | 3.6% | Deflated tire, sidewall puncture, rim contact |

---

## 3. YOLO11s Model Architecture & Training Dynamics

### 3.1 Training Configuration (`IMPPPP.ipynb`, Cells 85–86)
- **Base Architecture:** Ultralytics YOLO11s (`yolo11s.pt`, small variant for optimal edge latency).
- **Execution Hardware:** Google Colab Pro NVIDIA A100-SXM4-40GB GPU.
- **Software Stack:** Python 3.10, PyTorch 2.5.1+cu121, Ultralytics 8.3.49.
- **Hyperparameters:**
  - Epochs: 20
  - Image Resolution: $640 \times 640$ pixels
  - Batch Size: 16
  - Optimizer: AdamW (auto-learning rate scheduling)
  - Loss Function: CIoU loss + Distribution Focal Loss (DFL)
  - Augmentations: Mosaic, affine scaling, horizontal flip.
- **Training Wall Time:** **0.151 hours (~9.1 minutes)**.

### 3.2 Empirical Validation Metrics (Held-Out Val Set, 556 images)

| Class Name | Target Instances | Precision ($P$) | Recall ($R$) | mAP@0.50 | mAP@0.50:0.95 | Performance Category |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **ALL Classes** | **1,228** | **0.655** | **0.542** | **0.589** | **0.384** | Overall Baseline |
| `glass shatter` | 56 | 0.812 | 0.696 | **0.741** | 0.512 | Exceptional |
| `dent` | 358 | 0.684 | 0.561 | **0.619** | 0.408 | Robust |
| `tire flat` | 43 | 0.720 | 0.535 | **0.597** | 0.421 | High Precision |
| `lamp broken` | 136 | 0.615 | 0.522 | **0.546** | 0.356 | Moderate |
| `scratch` | 506 | 0.562 | 0.486 | **0.518** | 0.312 | Diffuse / Difficult |
| `crack` | 129 | 0.537 | 0.450 | **0.513** | 0.295 | Diffuse / Difficult |

```mermaid
xychart-beta
    title "CarDD YOLO11s Validation mAP50 by Class"
    x-axis ["glass shatter", "dent", "tire flat", "lamp broken", "scratch", "crack"]
    y-axis "mAP@0.50" 0.0 --> 0.8
    bar [0.741, 0.619, 0.597, 0.546, 0.518, 0.513]
```

### 3.3 Inference Latency Profile
- **Pre-process:** 1.8 ms per image
- **Inference (A100 GPU):** 2.4 ms per image
- **Inference (Local Intel Core i7 CPU):** ~45 – 65 ms per image
- **Post-process (NMS):** 1.1 ms per image
- **Total Pipeline Latency:** Under 70 ms on CPU, well within real-time interactive thresholds for Gradio / web APIs.

---

## 4. Confusion Modalities & Error Analysis

Inspection of confusion matrices and test visualizations (`IMPPPP.ipynb`, Cells 88–92) revealed two primary failure modes:

### 4.1 Fine Feature Confusion (`scratch` vs. `crack`)
- Scratches and hairline cracks share similar high-frequency linear spatial signatures.
- Cracks on dark painted bumpers are frequently classified as scratches ($18\%$ of crack ground-truth predicted as scratch).
- Conversely, deep key scratches penetrating the primer are occasionally misclassified as cracks.

### 4.2 Specular Reflections vs. True Defects
- Sunlight glares, streetlight reflections, and reflections of nearby trees or buildings onto polished curved body panels produce false positive `dent` and `scratch` predictions.
- **Design Implication:** Automatic defect penalization without user verification is dangerous and unviable. Human-in-the-loop review is mandatory.

---

## 5. Model Checkpoint Distinction & Strict Class Validation

A critical discovery of this investigation is the existence of two distinct files named `best.pt`:

```mermaid
flowchart TD
    subgraph DriveStorage["Google Drive Checkpoint"]
        D1["/content/drive/MyDrive/AutoValue_India/.../weights/best.pt"]
        D2["18.28 MB | SHA-256: dacbca419..."]
        D3["Classes (6): dent, scratch, crack,<br>glass_shatter, lamp_broken, tire_flat"]
    end
    subgraph LocalStorage["Local Workspace Checkpoint"]
        L1["models/best.pt"]
        L2["18.42 MB | SHA-256: 85a76fe86..."]
        L3["Classes (80): person, bicycle, car, ...<br>(Standard Ultralytics COCO Weights)"]
    end
    D3 -->|PASSED| V["Strict CarDD Validator"]
    L3 -->|REJECTED| V
```

### 5.1 Strict Validator Specification (`validate_yolo_cardd_classes`)
To prevent silent failure where a generic 80-class model is mistakenly used, AutoValue implements strict set equality:

```python
EXPECTED_CARDD_CLASSES = {
    'dent',
    'scratch',
    'crack',
    'glass_shatter',
    'lamp_broken',
    'tire_flat'
}
```

The validator:
1. Normalizes names (lowercased, spaces/hyphens converted to underscores).
2. Requires **exact set equality** (rejects both supersets and subsets).
3. If validation fails, inference halts with a descriptive `RuntimeError`.

---

## 6. Multi-Image Duplicate Defect Detection

When inspecting multiple photographs of the same vehicle (e.g. front-three-quarter and direct front view), the same physical damage is often captured twice.

### 6.1 Algorithmic De-duplication Logic
AutoValue implements dual-stage duplicate candidate flagging:

1. **Intra-Image Redundancy (NMS Residuals):**
   - Two bounding boxes on the same image with $\text{IoU} \ge 0.35$ and matching class are flagged as duplicates. The box with higher confidence is marked `PRIMARY`; the lower is marked `CANDIDATE_DUPLICATE`.
2. **Cross-Image Multi-View Matching:**
   - Detections across different images sharing the same class are compared on bounding geometry:
     $$\Delta_{\text{aspect}} = \left| \frac{w_1}{h_1} - \frac{w_2}{h_2} \right| < 0.40$$
     $$\text{Area Ratio} = \frac{\text{area}_1}{\text{area}_2} \in [0.40, 2.50]$$
   - Candidate pairs are flagged transparently for user confirmation.

### 6.2 Zero-Silent-Deletion Policy
In compliance with project governance:
- The system **never automatically purges** detections.
- All candidate duplicates are rendered in the Tier 2 Perception Log with an orange warning indicator.
- The UI provides a one-click button: `"Resolve Duplicates (Keep Primaries Only)"`, empowering the user to make the final determination.

---

## 7. Recommendations for AutoValue v2 Backend

1. **Retrieve Authentic Weights from Drive/Colab:**
   - In Phase 2/3, retrieve the authentic 18.28 MB `best.pt` (SHA-256: `dacbca...`) and replace the local placeholder `models/best.pt`.
2. **Confidence Thresholding:**
   - Enforce an operational detection threshold of `conf >= 0.25` and `iou >= 0.45` to balance recall against specular reflection false alarms.
3. **Decouple Vision Service:**
   - Encapsulate YOLO11s inside a standalone inference service (`DamagePerceptionService`) with clean input/output schemas returning normalized coordinates `[ymin, xmin, ymax, xmax]`, class label, confidence score, and unique detection ID.
