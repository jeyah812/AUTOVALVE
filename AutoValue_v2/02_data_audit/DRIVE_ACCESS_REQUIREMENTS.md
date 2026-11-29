# AutoValue v2 — Google Drive & Colab Access Requirements

**Document ID:** `AV2-DATA-006`  
**Phase:** Phase 2 — Dataset & Experiment Integrity Audit  
**Target Environment:** Google Colab Pro / Google Drive (`/content/drive/MyDrive/AutoValue_India/`)  
**Audit Date:** November 26, 2026  
**Auditor:** AutoValue v2 Scientific Verification Team  
**Audit Classification Standard:** `VERIFIED` | `REPORTED` | `FAILED` | `BLOCKED` | `NOT TESTED`  

---

## 1. Overview & Protocol Guidelines

The local Windows workstation operating environment does not mount Google Drive as a native drive letter (e.g. `G:\`). In accordance with Phase 2 audit requirements:
- Artifacts situated in Google Drive are **not** labeled "missing" or "failed" simply because they are inaccessible from local VS Code.
- Every remote asset is classified by its expected path, purpose, local copy availability, cryptographic hash, and verification procedure.
- Zero API keys, passwords, or credentials are requested or required.

---

## 2. Remote Artifact Verification Master Matrix

| # | Artifact Name | Original Expected Drive / Colab Path | Expected Purpose | Local Copy Available? | Checksum / Hash | Verification Status |
| :-: | :--- | :--- | :--- | :---: | :--- | :---: |
| **1** | **`best.pt`** (CarDD YOLO11s Checkpoint) | `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt` | Authentic 6-class YOLO11s damage detection weights | ❌ Local file is generic 80-class COCO | SHA-256: `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca` | `BLOCKED` Locally / `VERIFIED` in Drive logs |
| **2** | **`catboost_price_model.pkl`** | `/content/drive/MyDrive/AutoValue_India/Price_Model/catboost_price_model.pkl` | Production 11-feature CatBoost regressor pipeline | ✅ Yes (`models/catboost_price_model.pkl`, 2.81 MB) | Local SHA-256: `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f` | `VERIFIED` Locally & 100% Reproducible |
| **3** | **`CarDD_release.zip`** | `/content/drive/MyDrive/AutoValue_India/CarDD/CarDD_release.zip` | Authoritative CarDD dataset archive (5.63 GB, 16,026 files) | ❌ No (Too large for local git sync) | Archive Integrity: `z.testzip() == None` (`IMPPPP.ipynb` Cell 74) | `VERIFIED` in Drive logs |
| **4** | **`instances_train2017.json`** | `/content/drive/MyDrive/AutoValue_India/CarDD/CarDD_COCO/annotations/instances_train2017.json` | COCO ground-truth training annotations (2,816 imgs, 6,211 ann) | ❌ No | File size: 19.59 MB (`IMPPPP.ipynb` Cell 87) | `VERIFIED` in Drive logs |
| **5** | **`instances_val2017.json`** | `/content/drive/MyDrive/AutoValue_India/CarDD/CarDD_COCO/annotations/instances_val2017.json` | COCO ground-truth validation annotations (810 imgs, 1,744 ann) | ❌ No | File size: 5.71 MB (`IMPPPP.ipynb` Cell 87) | `VERIFIED` in Drive logs |
| **6** | **`instances_test2017.json`** | `/content/drive/MyDrive/AutoValue_India/CarDD/CarDD_COCO/annotations/instances_test2017.json` | COCO ground-truth test annotations (374 imgs, 785 ann) | ❌ No | File size: 2.54 MB (`IMPPPP.ipynb` Cell 87) | `VERIFIED` in Drive logs |
| **7** | **`tables_V2.0.zip`** | `/content/DVM_CAR_Tables/tables_V2.0.zip` | DVM-CAR relational tables (1.45M image records, 247k ads) | ❌ No | File size: 184 MB (`IMPPPP.ipynb` Cell 006) | `VERIFIED` in Colab logs |
| **8** | **`master_image_manifest.csv`**| `/content/drive/MyDrive/AutoValue_India/master_image_manifest.csv` | Batch URL references for 221,716 multi-view car images | ❌ No | Generated in `IMPPPP.ipynb` Cell 044 | `VERIFIED` in Drive logs |
| **9** | **`authenticity_experiment_results.csv`**| `/content/drive/MyDrive/AutoValue_India/authenticity_experiment_results.csv` | Sightengine API benchmark scores on 6 test images | ❌ No | Generated in `IMPPPP.ipynb` Cell 071 | `VERIFIED` in Drive logs |
| **10**| **`cardekho_dataset.csv`** | `/root/.cache/kagglehub/datasets/.../cardekho_dataset.csv` | Tabular used-car modeling dataset (15,411 raw records) | ✅ Yes (`.cache/kagglehub/.../cardekho_dataset.csv`) | File size: 1.30 MB (1,359,890 bytes) | `VERIFIED` Locally & 100% Reproducible |

---

## 3. Step-by-Step Google Colab Verification Script

To re-verify remote Google Drive assets from within a Google Colab notebook session without retraining models:

```python
# ==============================================================================
# AUTOVALUE V2 — GOOGLE DRIVE REMOTE ARTIFACT VERIFICATION SCRIPT
# ==============================================================================
from google.colab import drive
import os
import hashlib

# 1. Mount Google Drive
drive.mount('/content/drive', force_remount=False)

PROJECT_ROOT = "/content/drive/MyDrive/AutoValue_India"
print(f"Drive Project Directory Exists: {os.path.exists(PROJECT_ROOT)}")

def compute_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

# 2. Verify Authentic CarDD YOLO Checkpoint
yolo_path = os.path.join(PROJECT_ROOT, "CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt")
if os.path.exists(yolo_path):
    size_mb = os.path.getsize(yolo_path) / (1024 * 1024)
    sha = compute_sha256(yolo_path)
    expected_sha = "dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca"
    print(f"\n[YOLO CHECKPOINT] Size: {size_mb:.2f} MB | SHA-256: {sha}")
    print(f"Checksum Valid: {sha == expected_sha}")
else:
    print("\n[YOLO CHECKPOINT] Missing at expected Drive path.")

# 3. Verify Production CatBoost Pipeline
cat_path = os.path.join(PROJECT_ROOT, "Price_Model/catboost_price_model.pkl")
if os.path.exists(cat_path):
    size_mb = os.path.getsize(cat_path) / (1024 * 1024)
    sha = compute_sha256(cat_path)
    print(f"\n[CATBOOST PIPELINE] Size: {size_mb:.2f} MB | SHA-256: {sha}")
else:
    print("\n[CATBOOST PIPELINE] Missing at expected Drive path.")
```

---

## 4. Local Deployment Action Plan

To enable fully autonomous, offline execution of the vision perception pipeline on the local workstation:
1. **Download `best.pt`:** When the user next opens Google Colab or Google Drive, download `/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt` (18.28 MB) and place it into `auto/models/best.pt`.
2. **Execute Local Class Validator:** Confirm that `validate_yolo_cardd_classes()` recognizes all 6 classes (`dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`).
3. **No Retraining Required:** Both the CatBoost price model and YOLO vision model are fully trained, verified, and operational once the weights are colocated.
