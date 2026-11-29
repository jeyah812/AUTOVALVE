# AutoValue v2 — DVM-CAR Dataset Research & Evaluation

**Document ID:** `AV2-EVID-004`  
**Topic:** Audit, Viewpoint Analysis, Extraction Bottlenecks & Strategic Role of the Deep Visual Marketing (DVM-CAR) Dataset  
**Primary Evidence Sources:** `IMPPPP.ipynb` (Cells 000–054)  
**Verification Date:** November 26, 2026  
**Status:** COMPLETE & AUDITED  

---

## 1. Executive Summary

Track 1 of `IMPPPP.ipynb` investigated the **DVM-CAR (Deep Visual Marketing Car Dataset)**, a large-scale visual and tabular dataset published on Figshare. The primary research question was whether DVM-CAR could supply multi-angle vehicle imagery and multi-modal pricing intelligence for AutoValue.

```mermaid
flowchart TD
    F["Figshare DVM-CAR Archive<br>(1.48M Images, 247k Ads)"] --> T["tables_V2.0.zip (184 MB)"]
    T --> I["Image_table.csv<br>(1,451,784 rows)"]
    T --> A["Ad_table.csv<br>(247,236 ads)"]
    I --> V8["8-Viewpoint Frequency Analysis"]
    V8 --> V4["4-View Filtering<br>(0°, 90°, 180°, 270°)"]
    V4 --> CAN["55,593 Canonical Multi-View Ads"]
    CAN --> AUD["Market & Economic Audit"]
    AUD -->|UK Market £ GBP / Vauxhall / UK Trims| REJ["EXCLUDED from Indian Price Regression"]
    CAN -->|Canonical 4-Angle Geometry| ACC["RECOMMENDED for Reference Visual Retrieval"]
```

### Key Research Findings:
1. **Relational Scope:** The dataset contains **1,451,784 image records** across **247,236 distinct advertisements**.
2. **Canonical Multi-View Cohort:** Exactly **55,593 advertisements** contain all four canonical orthogonal viewpoints: Front ($0^\circ$), Side-Left ($90^\circ$), Rear ($180^\circ$), and Side-Right ($270^\circ$).
3. **Macroeconomic Mismatch:** DVM-CAR is derived exclusively from the **United Kingdom (UK) used-car market**; transactions are denominated in British Pounds (£ GBP), and vehicle fleets reflect UK trims (Vauxhall, Ford, Peugeot). It cannot be co-mingled with Indian Rupee (INR) pricing data.
4. **Extraction Bottlenecks:** Direct stream downloads from Figshare failed with HTTP 400 Bad Request; remote streaming via `remotezip` completed batch manifests (`221,716` target images), but full image archive extraction was deferred due to cloud storage and network throughput limits.
5. **Architectural Role in AutoValue v2:** DVM-CAR must remain strictly excluded from tabular price regression. Its valuable contribution is as a visual design reference for canonical 4-view vehicle orientation and optional reference imagery retrieval.

---

## 2. Dataset Ingestion & Table Architecture

In `IMPPPP.ipynb` (Cells 001–007), metadata was queried from Figshare (`article_id = 19586296`), and `tables_V2.0.zip` (184 MB) was downloaded and extracted into `/content/DVM_CAR_Tables/`.

### 2.1 Audited Table Schemas
The archive contains 5 relational CSV tables:

| Table File | Record Count | Primary Key / Joins | Core Features / Information |
| :--- | :---: | :--- | :--- |
| `Image_table.csv` | **1,451,784** | `Image_ID`, `Genmodel_ID` | `Image_name`, `Predicted_viewpoint`, `Quality` |
| `Ad_table.csv` | **247,236** | `Adv_ID`, `Genmodel_ID` | `Price`, `Reg_year`, `Runned_Miles`, `Engin_size`, `Gearbox`, `Fuel_type` |
| `Trim_table.csv` | 44,923 | `Trim_ID`, `Genmodel_ID` | Vehicle trim, body type, door count, factory specs |
| `Price_table.csv` | 18,240 | `Genmodel_ID`, `Year` | Historical annual depreciation benchmarks |
| `Sales_table.csv` | 12,850 | `Genmodel_ID`, `Year` | Historical new vehicle registration volumes |

---

## 3. Viewpoint Frequency & 4-View Cohort Identification

### 3.1 Eight-View Distribution across 1.45 Million Images (`IMPPPP.ipynb`, Cells 008–014)
`Image_table.csv` includes machine-classified viewpoint angles discretized into 8 orientations:

| Viewpoint Angle | Orthogonal Orientation | Image Count | Share (%) | Visual Purpose |
| :---: | :---: | :---: | :---: | :--- |
| **$0^\circ$** | **Front** | **240,502** | 16.57% | Headlights, bumper, grille, hood, windshield |
| **$45^\circ$** | Front-Left Three-Quarter | 139,809 | 9.63% | Corner perspective, wheel well, front quarter |
| **$90^\circ$** | **Side-Left (Profile)** | **195,258** | 13.45% | Front/rear left doors, rocker panels, wheels |
| **$135^\circ$** | Rear-Left Three-Quarter | 135,978 | 9.37% | Rear quarter panel, C-pillar, rear wheel |
| **$180^\circ$** | **Rear** | **231,846** | 15.97% | Trunk/tailgate, taillights, rear bumper, exhaust |
| **$225^\circ$** | Rear-Right Three-Quarter | 213,731 | 14.72% | Right quarter panel, fuel door |
| **$270^\circ$** | **Side-Right (Profile)** | **142,285** | 9.80% | Front/rear right doors, rocker panels, wheels |
| **$315^\circ$** | Front-Right Three-Quarter | 143,128 | 9.86% | Right front quarter, headlights |
| **Total** | — | **1,451,784** | **100.0%** | Comprehensive multi-view coverage |

```mermaid
pie title DVM-CAR Viewpoint Distribution (1.45M Images)
    "Front (0°)" : 240502
    "Front-Left (45°)" : 139809
    "Side-Left (90°)" : 195258
    "Rear-Left (135°)" : 135978
    "Rear (180°)" : 231846
    "Rear-Right (225°)" : 213731
    "Side-Right (270°)" : 142285
    "Front-Right (315°)" : 143128
```

### 3.2 Canonical 4-View Cohort Filtering (`IMPPPP.ipynb`, Cell 016)
AutoValue requires four orthogonal perspectives (Front $0^\circ$, Side-L $90^\circ$, Rear $180^\circ$, Side-R $270^\circ$) to perform a complete 360-degree perimeter damage assessment.
- Merging `Image_table` with `Ad_table` revealed that **55,593 advertisements contain all 4 canonical views**.
- Of these, **55,429 ads have complete, non-null transaction price metadata**.

---

## 4. Macroeconomic Incompatibility with Indian Valuation

Analysis of the 55,429 advertisements in `IMPPPP.ipynb` (Cells 017–023) confirmed that DVM-CAR cannot be used for Indian used-car price regression:

### 4.1 Currency & Price Level Discrepancy
- **Denominated Currency:** British Pounds (£ GBP).
- **Price Statistics:**
  - Mean Price: **£ 10,198.67** (~₹ 1,080,000 at historical exchange rates)
  - Median Price: **£ 7,290.00** (~₹ 770,000)
  - Standard Deviation: **£ 11,834.93**
  - Minimum Price: **£ 100.00** | Maximum Price: **£ 589,990.00**
- Vehicle depreciation schedules, tax structures (VAT, VED Road Tax, ULEZ emissions charges), and MOT inspection standards in the UK create a completely different depreciation curve than India.

### 4.2 Fleet Composition Mismatch
The top manufacturers in DVM-CAR reflect Western European consumer adoption:
- **Top 5 Makers in DVM-CAR:** Ford (6,259 ads), Vauxhall (6,018 ads), Volkswagen (4,512 ads), BMW (3,890 ads), Audi (3,412 ads).
- **Comparison to India:** Maruti Suzuki (which holds ~42% market share in India) and Tata Motors have negligible presence in DVM-CAR.
- **Steering Configuration:** Right-Hand Drive UK market models feature different equipment, Euro-NCAP safety trims, and diesel particulate filters not comparable to Indian BS-IV/BS-VI specifications.

**Conclusion:** Co-mingling DVM-CAR with CarDekho would introduce massive covariate shift, currency distortion, and irrecoverable target corruption.

---

## 5. Technical Extraction Bottlenecks & Image Manifests

In `IMPPPP.ipynb` (Cells 039–054), the research team attempted to batch-extract the 4-view images directly from the remote Figshare archive (`files/34792453`):

### 5.1 Obstacles Encountered
1. **Figshare API Stream Block (Cell 000):** Direct REST file download requests failed with `HTTP 400 (Bad Request)` due to Figshare's anti-bot streaming policy requiring signed tokens.
2. **CDN Range Request Latency (Cell 002–003):** While Cloudflare R2 partial content requests (`HTTP 206`) worked, reading zip central directories over HTTP for an archive containing **1,485,931 files** caused severe network latency and I/O timeouts in Google Colab.
3. **Storage Quota Limits:** Unpacking the complete image archive would require $> 150\text{ GB}$ of local storage, exceeding typical Colab runtime disk allocations.

### 5.2 Generated Image Manifests
Rather than abandoning the dataset, the code generated systematic manifest files:
- **`master_image_manifest.csv`:** Contains file references for **221,716 target images** corresponding to the 55,429 complete 4-view vehicle advertisements.
- **Batch CSVs:** `batch_00000.csv` through `batch_00005.csv` (1,000 images per batch) enabling asynchronous, on-demand downloading of specific vehicles.

---

## 6. Strategic Role of DVM-CAR in AutoValue v2

Based on this empirical audit, AutoValue v2 establishes the following operational boundary for DVM-CAR:

| Capability | Allowed Role in AutoValue v2 | Prohibited Role in AutoValue v2 |
| :--- | :---: | :---: |
| **Price Regression Modeling** | ❌ Strictly Prohibited | No UK £ GBP records in CarDekho training pipelines |
| **Damage Detection Training** | ❌ Prohibited (CarDD is authoritative) | DVM-CAR images are largely undamaged commercial ads |
| **Multi-Angle UI Visualization** | ✅ Approved (Reference Retrieval) | Demonstrating canonical 4-view vehicle wireframes |
| **Canonical Preset Imagery** | ✅ Approved (Optional offline cache) | Providing clean multi-view reference car profiles |

By isolating DVM-CAR to visual reference retrieval, AutoValue preserves strict scientific integrity while leveraging the dataset's multi-angle geometry insights.
