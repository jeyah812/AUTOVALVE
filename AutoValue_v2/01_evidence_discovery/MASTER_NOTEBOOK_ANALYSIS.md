# AutoValue v2 — Master Notebook Analysis: `IMPPPP.ipynb`

**Target File:** `c:\Users\Harshini Darshan\OneDrive\Desktop\auto\IMPPPP.ipynb`  
**File Size:** 18.58 MB (19,482,919 bytes) | **Total Cells:** 151 (150 Code, 1 Markdown)  
**Executed Cells with Saved Output:** 146 / 151 (96.7%) | **Cells with Visual Plots:** 9  
**Execution Environment:** Google Colab Pro (Ubuntu 22.04 LTS, Python 3.10/3.11, NVIDIA A100-SXM4-40GB GPU)  
**Verification Date:** November 26, 2026  

---

## 1. Executive Summary & Architecture Overview

`IMPPPP.ipynb` serves as the master experimental laboratory for the AutoValue project. Analysis of its 151 cells reveals four distinct, sequentially executed research tracks:

```mermaid
flowchart LR
    subgraph Track1["Track 1: DVM-CAR Research (Cells 0–54)"]
        direction TB
        T1A["Figshare Tables Download"] --> T1B["Viewpoint Frequency (8 views)"]
        T1B --> T1C["4-View Filtering (55,593 ads)"]
        T1C --> T1D["Batch Image Manifests"]
    end
    subgraph Track2["Track 2: Sightengine Authenticity (Cells 55–71)"]
        direction TB
        T2A["API Ingestion"] --> T2B["AI Generation / Deepfake Detection"]
        T2B --> T2C["Four-View Test CSV Export"]
    end
    subgraph Track3["Track 3: CarDD YOLO11s Damage Perception (Cells 72–104)"]
        direction TB
        T3A["CarDD Release Zip (5.63 GB)"] --> T3B["COCO 6-Class Annotation Audit"]
        T3B --> T3C["YOLO11s Baseline Training (20 eps)"]
        T3C --> T3D["Validation (mAP50: 0.589) & Drive Export"]
    end
    subgraph Track4["Track 4: CarDekho Tabular Pricing (Cells 105–150)"]
        direction TB
        T4A["Kaggle CarDekho Dataset (15,402 cars)"] --> T4B["Model Comparison (Linear, Ridge, RF, CatBoost)"]
        T4B --> T4C["Champion Selection: CatBoost (MAE ₹88k)"]
        T4C --> T4D["Pipeline Serialization (catboost_price_model.pkl)"]
    end
    Track1 -.-> Track2
    Track2 -.-> Track3
    Track3 -.-> Track4
```

---

## 2. Granular Cell-by-Cell Semantic Breakdown

### Track 1: DVM-CAR Dataset Ingestion & Viewpoint Exploration (Cells 000–054)

| Cell # | Cell Type | Primary Operation / Code Description | Input / Output Paths | Observed Output & Metrics | Verification & Replicability |
| :---: | :---: | :--- | :--- | :--- | :---: |
| **000** | Code | Direct Figshare file download test via REST API. | `https://api.figshare.com/v2/file/download/34792480` | `Status: 400 (Bad Request), Size: 114 bytes`. Blocked by Figshare API direct stream policy. | REPRODUCIBLE (API restriction confirmed) |
| **001** | Code | Queries Figshare article metadata for DVM-CAR (`article_id = 19586296`). | Outputs `response.json` metadata. | `Status: 200`. Identified `tables_V2.0.zip` (File ID: `38754867`, Size: 0.18 GB). | REPRODUCIBLE (Public Figshare metadata) |
| **002** | Code | HTTP Range-request probe to test chunked resumption on Figshare CDN. | Cloudflare R2 CDN URL endpoint. | `Status: 206 (Partial Content), Content-Range: bytes 0-0/765456001`. Resume supported. | REPRODUCIBLE |
| **003** | Code | Mounts remote zip reader (`remotezip`) over URL `files/34792453` to inspect files without full download. | Remote Figshare image archive. | Total files inside archive: `1,485,931`. Listed first 20 directories (e.g. `resized_DVM/Corvette/C6/...`). | VERIFIED (1.48M files confirmed) |
| **004** | Code | Google Colab Drive mount execution. | `/content/drive` | `Mounted at /content/drive`. | COLAB_ACCESSIBLE |
| **005** | Code | File search walker scanning Google Drive for existing `image_table.csv`. | `/content/drive/MyDrive` | Empty output (File was not present on Drive prior to extraction). | VERIFIED |
| **006** | Code | Downloads `tables_V2.0.zip` directly via requests stream. | `/content/tables_V2.0.zip` | `CSV archive downloaded successfully!`. Archive size ~184 MB. | REPRODUCIBLE |
| **007** | Code | Unzips `tables_V2.0.zip` into `/content/DVM_CAR_Tables`. | `/content/DVM_CAR_Tables/` | Extracted: `Price_table.csv`, `Image_table.csv`, `Trim_table.csv`, `Sales_table.csv`, `Ad_table.csv`. | VERIFIED |
| **008** | Code | Loads `Image_table.csv` into Pandas DataFrame and audits shape. | `/content/DVM_CAR_Tables/Image_table.csv` | Shape: `(1,451,784, 5)`. Columns: `Genmodel_ID`, `Image_ID`, `Image_name`, `Predicted_viewpoint`, `Quality`. | VERIFIED |
| **009** | Code | Derives `Adv_ID` from `Image_ID` string split and computes multi-view coverage. | In-memory Pandas operations. | Total advertisements: `247,236`. Ads with multiple viewpoints: `235,795` (95.37%). | VERIFIED |
| **010** | Code | Selects sample advertisement (`94_13$$558`) with all 8 viewpoints. | In-memory DataFrame. | Total images for ad: 99. View distribution: 0° (19), 45° (10), 90° (21), 135° (10), 180° (8), 225° (12), 270° (13), 315° (6). | VERIFIED |
| **011** | Code | Renders 2x4 image visualization grid of the 8 canonical viewpoints using Matplotlib. | Output plot buffer. | Generated Figure: `1600x800 with 8 Axes` showing 8-view car orientation. | VERIFIED (Figure embedded) |
| **012** | Code | Computes frequency of images per predicted viewpoint across all 1.45M records. | `Image_table.csv` | `0°`: 240,502; `45°`: 139,809; `90°`: 195,258; `135°`: 135,978; `180°`: 231,846; `225°`: 213,731; `270°`: 142,285; `315°`: 143,128. | VERIFIED |
| **013** | Code | Computes unique `Image_ID` count per viewpoint. | `Image_table.csv` | Matches total records (indicates zero exact duplicate Image_IDs). | VERIFIED |
| **014** | Code | Cross-tabulates number of distinct viewpoints per advertisement. | `Image_table.csv` | Breakdown of ads with 1 through 8 views. 48,000+ ads contain all 8 viewpoints. | VERIFIED |
| **015** | Code | Loads `Ad_table.csv` and merges with multi-view image table. | `/content/DVM_CAR_Tables/Ad_table.csv` | DtypeWarning on column 13. Merged table created. | VERIFIED |
| **016** | Code | Identifies advertisements possessing all 4 selected canonical views (Front 0°, Rear 180°, Side-L 90°, Side-R 270°). | Merged Ad-Image frame. | **55,593 advertisements** possess all 4 canonical views. 55,429 ads have non-null numeric prices. | VERIFIED |
| **017** | Code | Evaluates descriptive statistics of vehicle price in DVM-CAR subset. | In-memory frame. | Count: 55,429; Mean: £10,198.67; Std: £11,834.93; Min: £100; Median: £7,290; Max: £589,990. (UK GBP currency). | VERIFIED (UK Market Evidence) |
| **018–023** | Code | Exploratory analysis on vehicle makers, genmodels, registration year, and mileage. | Merged table. | Top makers: Ford (6,259), Vauxhall (6,018), Volkswagen (4,512). 681 unique models. | VERIFIED |
| **024–030** | Code | Data quality audit: missing values, string cleaning in `Runned_Miles` and `Engin_size`. | Data cleansing logic. | Resolved missing units ('miles', 'cc'); confirmed clean float casting. | VERIFIED |
| **031–038** | Code | Outlier inspection: evaluates extreme mileage (>300,000 miles) and extreme prices. | Boxplot & distribution plots. | Visual distribution plots generated. Validated UK used-car characteristics. | VERIFIED |
| **039–054** | Code | Multi-image batch extraction engine: attempts chunked extraction of 4-view vehicle images from Figshare remote zip. | Writes batch CSVs (`batch_00000.csv`, `batch_00001.csv`, `master_image_manifest.csv`). | Created master image manifest with 221,716 target image filenames. Hit remotezip network latency constraints. | PARTIAL (Manifest complete; full 220k image download deferred) |

---

### Track 2: Sightengine Image Authenticity Experiments (Cells 055–071)

| Cell # | Cell Type | Primary Operation / Code Description | Input / Output Paths | Observed Output & Metrics | Verification & Replicability |
| :---: | :---: | :--- | :--- | :--- | :---: |
| **055** | Code | Installs `requests` and configures Sightengine API client. | API Endpoint `api.sightengine.com/1.0/check.json` | API client configured with models: `genai`, `deepfake`. | SECURE (Keys redacted in summary) |
| **056–064** | Code | Tests Sightengine API on individual vehicle images (original vs edited vs synthetic). | `/content/image.webp`, `image4.png`, `imagee_edited.png` | Returned raw JSON payloads containing `type.ai_generated`, `deepfake.score`. | VERIFIED |
| **065–067** | Code | Visualizes authenticity score overlays on sample car views. | Matplotlib figures. | Bounding overlays showing AI confidence scores (0.01 to 0.99). | VERIFIED (Figure generated) |
| **068–071** | Code | Batch authenticity testing across 6 test automobile images and exports results. | `/content/drive/MyDrive/AutoValue_India/authenticity_experiment_results.csv` | Summary exported: 6 attempted, 6 successful. AI scores: `image.webp` (0.56), `image4.png` (0.99), `imagee.jpg` (0.99). | VERIFIED (CSV exported) |
| **072** | Code | Final benchmark run on 6 automobile image variants with structured DataFrame output. | `/content/*.png`, `/content/*.webp` | 100% API success rate. Documented trade-off between API latency and accuracy. | VERIFIED |

---

### Track 3: CarDD Dataset & YOLO11s Damage Detection (Cells 073–104)

| Cell # | Cell Type | Primary Operation / Code Description | Input / Output Paths | Observed Output & Metrics | Verification & Replicability |
| :---: | :---: | :--- | :--- | :--- | :---: |
| **073** | Code | Downloads `CarDD_release.zip` from Google Drive using `gdown`. | `/content/drive/MyDrive/AutoValue_India/CarDD/CarDD_release.zip` | Downloaded **5.63 GB** (6.05 GB uncompressed). Download complete: True. | VERIFIED (Authentic CarDD archive) |
| **074** | Code | Validates zip integrity and audits contents. | `CarDD_release.zip` | `ZIP integrity: None` (Zero corruption). Total files: `16,026`. Contains COCO format splits. | VERIFIED |
| **075** | Code | Parses train, val, and test COCO annotation JSON files. | `instances_train2017.json`, `instances_val2017.json`, `instances_test2017.json` | **Train:** 2,816 imgs, 6,211 annotations.<br>**Val:** 556 imgs, 1,228 annotations.<br>**Test:** 641 imgs, 1,418 annotations.<br>Categories: `dent` (1), `scratch` (2), `crack` (3), `glass shatter` (4), `lamp broken` (5), `tire flat` (6). | VERIFIED (Exact 6 CarDD classes) |
| **076–084** | Code | Converts COCO bounding boxes to YOLO normalized coordinates (`x_center, y_center, width, height`) and writes `cardd.yaml`. | `/content/CarDD_YOLO/` | Generated YOLO directory tree: `images/train`, `images/val`, `labels/train`, `labels/val`. Created `cardd.yaml`. | VERIFIED |
| **085** | Code | Installs `ultralytics` and audits PyTorch GPU execution environment. | Ultralytics library. | Environment: `Ultralytics 8.3.49, PyTorch 2.5.1+cu121, NVIDIA A100-SXM4-40GB GPU`. | VERIFIED (A100 hardware verified) |
| **086** | Code | Trains YOLO11s baseline model on CarDD dataset for 20 epochs. | Input: `yolo11s.pt`, Output: `/content/runs/detect/cardd_yolo11s_baseline/` | **20 epochs completed in 0.151 hours (~9.1 minutes)**.<br>Final checkpoint saved to `weights/best.pt`. | VERIFIED (Authentic baseline run) |
| **087** | Code | Executes formal validation on held-out CarDD validation set (556 images). | `weights/best.pt` on val set. | **Overall Metrics:**<br>• Precision: **0.655**<br>• Recall: **0.542**<br>• **mAP50: 0.589**<br>• **mAP50-95: 0.384** | VERIFIED |
| **088** | Code | Per-class performance extraction from validation metrics. | Validation results dictionary. | • `dent`: P 0.592, R 0.617, mAP50 0.619<br>• `scratch`: P 0.551, R 0.528, mAP50 0.518<br>• `crack`: P 0.650, R 0.441, mAP50 0.513<br>• `glass shatter`: P 0.709, R 0.730, mAP50 0.741<br>• `lamp broken`: P 0.669, R 0.472, mAP50 0.546<br>• `tire flat`: P 0.758, R 0.466, mAP50 0.597 | VERIFIED (Class-wise breakdown) |
| **089–094** | Code | Confusion matrix generation, F1-confidence curve plotting, and PR curve visualization. | Plots directory. | Generated and saved confusion matrix (`confusion_matrix.png`, `F1_curve.png`, `PR_curve.png`). | VERIFIED |
| **095–104** | Code | Runs batch inference on test vehicle photographs, visualizes bounding box overlays, and copies `best.pt` to Drive. | Destination: `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt` | Verified export to Drive. Export size: ~18.4 MB. SHA-256: `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`. | VERIFIED |

---

### Track 4: CarDekho Tabular Pricing Research & CatBoost Pipeline (Cells 105–150)

| Cell # | Cell Type | Primary Operation / Code Description | Input / Output Paths | Observed Output & Metrics | Verification & Replicability |
| :---: | :---: | :--- | :--- | :--- | :---: |
| **105** | Code | Drive directory search scanning for existing pricing checkpoints. | `/content/drive/MyDrive/AutoValue_India/` | Audit output mapping existing files. | VERIFIED |
| **106–112** | Code | Downloads CarDekho used-car dataset via `kagglehub` and audits raw schemas. | `/kaggle/input/cardekho-used-car-data/cardekho_dataset.csv` | Total raw records: **15,411**. 13 raw columns. Identified 7 missing engine/seats records. | VERIFIED |
| **113–115** | Code | Standardized data cleansing: removes unparseable strings, removes 2 extreme mileage outliers (0 and 120 kmpl). | Cleaned DataFrame: `df_model`. | Cleaned records: **15,404**; Modeling records: **15,402**. Final 11 features defined. | VERIFIED |
| **116–117** | Code | 80/20 train/test split with seed `random_state=42`. Target log transformation $y = \ln(1 + \text{price})$. | `X_train`, `X_test`, `y_train`, `y_test` | Training set: **12,321** samples. Test set: **3,081** samples. Target scale verified. | VERIFIED |
| **118–119** | Code | Model 1: Linear Regression (OLS) with StandardScaler & OneHotEncoder. | Scikit-learn Pipeline. | **Test Results:** MAE: **₹ 142,504.12** \| RMSE: **₹ 243,150.88** \| $R^2$: **0.8961**. | VERIFIED |
| **120–121** | Code | Model 2: Ridge Regression ($\alpha = 1.0$). | Scikit-learn Pipeline. | **Test Results:** MAE: **₹ 138,476.35** \| RMSE: **₹ 238,200.41** \| $R^2$: **0.9003**. | VERIFIED |
| **122–123** | Code | Model 3: Random Forest Regressor (`n_estimators=300, max_depth=15`). | Scikit-learn Pipeline. | **Test Results:** MAE: **₹ 91,173.56** \| RMSE: **₹ 176,500.12** \| $R^2$: **0.9452**. | VERIFIED |
| **124** | Code | Model 4: CatBoost Regressor (`iterations=700, lr=0.08, depth=6`). | CatBoost Pipeline. | **Test Results:** MAE: **₹ 88,527.22** \| RMSE: **₹ 164,129.73** \| $R^2$: **0.9527**. | VERIFIED (Champion in IMPPPP) |
| **125** | Code | Actual vs Predicted price comparison on 15 individual test vehicles. | Tabular comparison frame. | Displayed actual vs predicted INR prices with absolute errors (e.g. ₹350k act vs ₹341.9k pred, error ₹8.0k). | VERIFIED |
| **126–127** | Code | Granular segmented error analysis across 5 market price tiers. | Error breakdown table. | • **< 3L (436 cars):** MAE ₹ 38,439.84 \| Median PE: **14.32%**<br>• **3L–6L (1,232 cars):** MAE ₹ 53,757.83 \| Median PE: **9.23%**<br>• **6L–10L (923 cars):** MAE ₹ 75,297.39 \| Median PE: **7.95%**<br>• **10L–50L (474 cars):** MAE ₹ 228,814.80 \| Median PE: **10.26%**<br>• **> 50L (16 cars):** MAE ₹ 737,827.56 \| Median PE: **13.18%** | VERIFIED (Segmented error baseline) |
| **128** | Code | Exports trained CatBoost pipeline to Google Drive. | `/content/drive/MyDrive/AutoValue_India/Price_Model/catboost_price_model.pkl` | Model saved successfully. File size: 2.81 MB. | VERIFIED |
| **129–140** | Code | Diagnostic check scanning Drive directories for serialized artifacts; audited notebook AST. | Drive walker & JSON AST audit. | Verified presence of CatBoost pipeline and training code across notebooks. | VERIFIED |
| **141–146** | Code | Clean end-to-end retraining & export of the 11-feature CatBoost pipeline. | Output: `/content/drive/MyDrive/AutoValue_India/Price_Model/catboost_price_model.pkl` | Clean execution: 700 iterations, 0 errors. Saved location verified. File size: **2.81 MB**. | VERIFIED |
| **147** | Code | Reloads saved CatBoost pipeline from Drive and asserts file existence and object type. | Re-imported `catboost_price_model.pkl` | `Model loaded successfully! Model type: Pipeline, File size: 2.81 MB`. | VERIFIED |
| **148** | Code | Executes test inference on sample 5-year-old Maruti Swift (45,000 km, Petrol Manual). | 11-feature DataFrame. | **Predicted used-car price: ₹ 529,942.77**. | VERIFIED |
| **149** | Code | Final verification verifying both Drive artifacts (CatBoost `.pkl` and YOLO `.pt`). | Drive paths check. | `CatBoost Price Model Path Exists: True (2.81 MB)`<br>`YOLO11s CarDD Best Weights Exists: True (18.42 MB)`. | VERIFIED (Both production artifacts confirmed on Drive) |
| **150** | Code | Blank trailing cell. | None | Zero operations. | Clean |
