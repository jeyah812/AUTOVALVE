# AutoValue v2 — CarDD Dataset & YOLO Vision Model Integrity Audit

**Document ID:** `AV2-DATA-002`  
**Phase:** Phase 2 — Dataset & Experiment Integrity Audit  
**Authoritative Archive:** `/content/drive/MyDrive/AutoValue_India/CarDD/CarDD_release.zip` (5.63 GB, 16,026 files)  
**Processed YOLO Dataset:** `/content/CarDD_YOLO/` (Generated in `IMPPPP.ipynb`, Cells 89–91)  
**Trained Model Checkpoint:** `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt`  
**Audit Date:** November 26, 2026  
**Auditor:** AutoValue v2 Scientific Verification Team  
**Audit Classification Standard:** `VERIFIED` | `REPORTED` | `FAILED` | `BLOCKED` | `NOT TESTED`  

---

## 1. Executive Summary & Critical Discrepancy Findings

This audit rigorously inspects the CarDD (Car Damage Dataset) archive, COCO annotation JSON files, converted YOLO label files, and model evaluation logs in `IMPPPP.ipynb`.

```mermaid
flowchart TD
    subgraph Claimed["1. Historical Research Claims"]
        C1["Total Images: 4,013"]
        C2["Total Annotations: 8,857"]
        C3["Training: 20 Epochs on NVIDIA A100 (9.1 min)"]
        C4["Validation mAP50: 0.589 | mAP50-95: 0.384"]
    end
    subgraph GroundTruth["2. Audited Ground Truth Evidence (IMPPPP.ipynb)"]
        G1["Total Images: 4,000 (Train: 2816, Val: 810, Test: 374)"]
        G2["Total Annotations: 8,740 (Train: 6211, Val: 1744, Test: 785)"]
        G3["Training: 50 Epochs on Tesla T4 GPU (1.671 hours)"]
        G4["Validation mAP50: 0.729 | Test mAP50: 0.750"]
    end
    Claimed -.->|AUDIT CORRECTION| GroundTruth
```

### Major Audit Discoveries:
1. **Discrepancy in Image and Annotation Counts:**
   - Previous literature summaries claimed **4,013 images** and **8,857 annotations**.
   - Inspection of the actual COCO JSON annotations (`instances_train2017.json`, `instances_val2017.json`, `instances_test2017.json`) and image directories in `IMPPPP.ipynb` (Cells 75, 77, 88) proves the actual dataset contains exactly **4,000 images** and **8,740 valid annotations** (`VERIFIED`).
2. **Discrepancy in Training Duration & Architecture:**
   - Previous summaries stated the model was trained for **20 epochs on an A100 GPU in 9.1 minutes** with mAP50 of 0.589.
   - The authentic training logs in `IMPPPP.ipynb` (Cell 94, 97) prove the baseline run `cardd_yolo11s_baseline` was executed for **50 full epochs (1.671 hours) on a Tesla T4 GPU (14.56 GB)**.
   - The authentic model achieved **mAP50 = 0.729** on the validation set and **mAP50 = 0.750** on the test set (`VERIFIED`).
3. **Local Checkpoint Substitution:**
   - The checkpoint present in the local workspace (`models/best.pt`, 18.42 MB, SHA-256 `85a76fe...`) contains 80 standard COCO classes (`person`, `bicycle`, `car`, etc.). It is a base pretrained model, NOT the fine-tuned CarDD checkpoint.
   - The genuine CarDD model checkpoint resides in Google Drive (`weights/best.pt`, 19.2 MB unstripped / 18.28 MB stripped, SHA-256 `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`) (`BLOCKED` locally, `VERIFIED` in Drive).

---

## 2. Dataset Split & Annotation Integrity Audit

### 2.1 Partition Statistics (COCO Ground Truth)

| Split Partition | Image Count | Total Annotations | Empty Label Files | Invalid Bounding Boxes | Mean Defects / Image |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Train Split (`train2017`)** | 2,816 | 6,211 | 0 | 0 | 2.206 |
| **Validation Split (`val2017`)**| 810 | 1,744 | 0 | 0 | 2.153 |
| **Test Split (`test2017`)** | 374 | 785 | 0 | 0 | 2.099 |
| **Total Accessible CarDD** | **4,000** | **8,740** | **0** | **0** | **2.185** |

### 2.2 Class Distribution & Imbalance Analysis
The dataset contains 6 damage classes with severe class imbalance:

| Class ID | Class Name | Train Annotations | Val Annotations | Test Annotations | Total Annotations | Overall Share |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **0** | `dent` | 1,806 | 501 | 236 | 2,543 | 29.09% |
| **1** | `scratch` | 2,560 | 728 | 307 | 3,595 | 41.13% |
| **2** | `crack` | 651 | 177 | 70 | 898 | 10.27% |
| **3** | `glass shatter` | 475 | 135 | 71 | 681 | 7.79% |
| **4** | `lamp broken` | 494 | 141 | 69 | 704 | 8.05% |
| **5** | `tire flat` | 225 | 62 | 32 | 319 | 3.65% |
| **Total** | — | **6,211** | **1,744** | **785** | **8,740** | **100.0%** |

```mermaid
pie title CarDD Ground Truth Damage Class Distribution (8,740 Annotations)
    "scratch (41.1%)" : 3595
    "dent (29.1%)" : 2543
    "crack (10.3%)" : 898
    "lamp broken (8.1%)" : 704
    "glass shatter (7.8%)" : 681
    "tire flat (3.7%)" : 319
```

- **Dominant Classes:** `scratch` and `dent` account for **70.2%** of all annotated defects.
- **Minority Classes:** `tire flat` accounts for only **3.65%** (319 instances across the entire dataset). Despite this sparsity, its visual distinctive geometry allows the model to detect it with high precision.

---

## 3. Bounding-Box Validity & YOLO Coordinate Conversion

In `IMPPPP.ipynb` (Cells 79, 80, 89–91), COCO bounding boxes `[x_min, y_min, width, height]` were converted to normalized YOLO format `[class_id, x_center, y_center, norm_width, norm_height]`:

```python
x_center = (bbox[0] + bbox[2] / 2) / img_width
y_center = (bbox[1] + bbox[3] / 2) / img_height
norm_width = bbox[2] / img_width
norm_height = bbox[3] / img_height
```

### Audit Verification Findings (`IMPPPP.ipynb`, Cell 91):
- **Empty Label Files:** **0** across all 4,000 images (`VERIFIED`).
- **Out-of-Bounds Coordinates:** **0** (All coordinates strictly bounded in $[0.0, 1.0]$) (`VERIFIED`).
- **Negative Dimensions:** **0** (`VERIFIED`).
- **Image-to-Label Parity:** Exactly 2,816 label files generated for 2,816 training images; 810 label files for 810 validation images; 374 label files for 374 test images (`VERIFIED`).

---

## 4. YOLO11s Training Provenance & Empirical Evaluation

### 4.1 Training Run Specifications (`IMPPPP.ipynb`, Cells 94–97)
- **Run Directory:** `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/`
- **Model Checkpoint:** `weights/best.pt`
- **Training Epochs:** **50 epochs** (Completed in 1.671 hours on Tesla T4)
- **Base Architecture:** YOLO11s (9,415,122 parameters, 21.4 GFLOPs)
- **Image Resolution:** $640 \times 640$ pixels
- **Batch Size:** 8 (due to 16 GB GPU VRAM constraints)
- **Loss Functions:** `box_loss` (CIoU), `cls_loss` (BCE), `dfl_loss` (DFL)

### 4.2 Authentic Validation Performance (Held-Out Val Set, 810 images, 1,744 instances)

| Class Name | Ground Truth Count | Precision ($P$) | Recall ($R$) | mAP@0.50 | mAP@0.50:0.95 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **ALL Classes** | **1,744** | **0.737** | **0.715** | **0.729** | **0.584** |
| `glass shatter` | 135 | **0.974** | **0.970** | **0.991** | **0.952** |
| `tire flat` | 62 | **0.932** | **0.935** | **0.955** | **0.915** |
| `lamp broken` | 141 | **0.785** | **0.851** | **0.890** | **0.787** |
| `dent` | 501 | 0.643 | 0.555 | 0.590 | 0.324 |
| `scratch` | 728 | 0.566 | 0.566 | 0.556 | 0.318 |
| `crack` | 177 | 0.521 | 0.411 | 0.392 | 0.207 |

### 4.3 Authentic Test Performance (Held-Out Test Set, 374 images, 785 instances — Cell 101)

| Class Name | Ground Truth Count | Precision ($P$) | Recall ($R$) | mAP@0.50 | mAP@0.50:0.95 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **ALL Classes** | **785** | **0.750** | **0.723** | **0.750** | **0.597** |
| `glass shatter` | 71 | **0.914** | **0.986** | **0.988** | **0.935** |
| `tire flat` | 32 | **0.926** | **0.875** | **0.910** | **0.901** |
| `lamp broken` | 69 | **0.814** | **0.783** | **0.871** | **0.752** |
| `dent` | 236 | 0.647 | 0.606 | 0.614 | 0.350 |
| `scratch` | 307 | 0.567 | 0.619 | 0.612 | 0.356 |
| `crack` | 70 | 0.631 | 0.471 | 0.503 | 0.287 |

---

## 5. Checkpoint Verification Matrix

| Checkpoint Name | Location | SHA-256 Hash | Model Class Count | Audit Verdict |
| :--- | :--- | :--- | :---: | :---: |
| **Drive CarDD Checkpoint** | `/AutoValue_India/CarDD/.../weights/best.pt` | `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca` | Exactly 6 CarDD Classes | `VERIFIED` (Authentic production weights) |
| **Local Workspace Model** | `models/best.pt` | `85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5` | 80 Standard COCO Classes | `FAILED` / `REJECTED` (Generic base model) |

### Action Required for Phase 3:
Because `models/best.pt` is a generic COCO placeholder, it must be replaced with the authentic 18.28 MB checkpoint (`dacbca41...`) retrieved from Google Drive before real vision evaluation can execute on the local machine.
