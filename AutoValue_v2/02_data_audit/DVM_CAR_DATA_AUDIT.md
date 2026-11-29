# AutoValue v2 — DVM-CAR Relational Metadata & Viewpoint Audit

**Document ID:** `AV2-DATA-003`  
**Phase:** Phase 2 — Dataset & Experiment Integrity Audit  
**Authoritative Source Archive:** Figshare DVM-CAR Repository (Article ID: `19586296`, File ID: `38754867`)  
**Processed Ingestion Path:** `/content/DVM_CAR_Tables/` (`IMPPPP.ipynb`, Cells 000–054)  
**Audit Date:** November 26, 2026  
**Auditor:** AutoValue v2 Scientific Verification Team  
**Audit Classification Standard:** `VERIFIED` | `REPORTED` | `FAILED` | `BLOCKED` | `NOT TESTED`  

---

## 1. Executive Summary & Audit Verdict

This audit reviews the data integrity, relational structure, viewpoint taxonomy, and macroeconomic applicability of the Deep Visual Marketing (DVM-CAR) dataset.

```mermaid
flowchart TD
    subgraph Relational["1. DVM-CAR Relational Structure"]
        IT["Image_table.csv<br>(1,451,784 records)"]
        AT["Ad_table.csv<br>(247,236 ads)"]
        ST["Sales_table.csv<br>(12,850 records)"]
    end
    subgraph Geometry["2. Viewpoint Geometry"]
        V8["8 Total Viewpoint Angles<br>(0°, 45°, 90°, 135°, 180°, 225°, 270°, 315°)"]
        V4["4 Canonical Orthogonal Views<br>(Front 0°, Side-L 90°, Rear 180°, Side-R 270°)"]
    end
    subgraph Integrity["3. Multi-View Cohort"]
        COH["55,593 Ads with Complete 4-View Geometry<br>(55,429 Non-Null GBP Prices)"]
    end
    subgraph Market["4. Macroeconomic Audit"]
        UK["UK Automotive Market<br>Currency: £ GBP | Fleet: Vauxhall/Ford"]
        IND["Indian Used-Car Market<br>Currency: ₹ INR | Fleet: Maruti/Hyundai"]
    end
    IT --> V8 --> V4 --> COH
    AT --> COH
    COH --> UK
    UK -.->|INCOMPATIBLE / COVARIATE SHIFT| IND
```

| Audit Dimension | Empirical Ground Truth | Audit Verdict | Strategic Ruling |
| :--- | :---: | :---: | :--- |
| **Total Image Records** | 1,451,784 rows | `VERIFIED` | Present in `Image_table.csv` |
| **Total Advertisement Records** | 247,236 ads | `VERIFIED` | Present in `Ad_table.csv` |
| **Image-to-Ad Mapping** | Reliable via `Adv_ID` split | `VERIFIED` | Deterministic key relationship |
| **8-Viewpoint Frequency** | Fully tabulated across 1.45M rows | `VERIFIED` | Categorized in `IMPPPP.ipynb` Cell 012 |
| **Canonical 4-View Ads** | **55,593 advertisements** | `VERIFIED` | Exactly contains 0°, 90°, 180°, 270° |
| **Non-Null 4-View Pricing** | **55,429 advertisements** | `VERIFIED` | Contains complete transaction price |
| **Full Image Archive Ingestion** | Manifest generated; images deferred | `REPORTED` | Remotezip latency / 150GB disk ceiling |
| **Cross-Border Market Merging** | Incompatible (£ GBP vs ₹ INR) | `VERIFIED` | Strictly prohibited from price regression |

---

## 2. Relational Table Schema & Foreign Key Mapping

In `IMPPPP.ipynb` (Cells 006–015), `tables_V2.0.zip` (184 MB) was extracted and audited:

### 2.1 Table Schemas
1. **`Image_table.csv` (1,451,784 rows, 5 columns):**
   - `Genmodel_ID`: Automobile generation identifier (foreign key to `Trim_table`).
   - `Image_ID`: Compound identifier string (e.g. `94_13$$558_image_12.jpg`).
   - `Image_name`: Filename on remote Figshare CDN.
   - `Predicted_viewpoint`: Integer degree orientation `[0, 45, 90, 135, 180, 225, 270, 315]`.
   - `Quality`: Binary image sharpness / resolution score.
2. **`Ad_table.csv` (247,236 rows, 14 columns):**
   - `Adv_ID`: Unique vehicle listing advertisement key.
   - `Price`: Vehicle asking price in British Pounds (£ GBP).
   - `Reg_year`: Registration year `[1990, 2021]`.
   - `Runned_Miles`: Mileage reading in miles.
   - `Engin_size`: Displacement string (e.g. `1.6L`, `1995cc`).
   - `Gearbox`: Transmission (`Manual`, `Automatic`).
   - `Fuel_type`: Fuel category (`Petrol`, `Diesel`, `Hybrid`).
3. **`Sales_table.csv` (12,850 rows):**
   - Contains annual sales registration figures in the United Kingdom by generation model.

### 2.2 Key Join Integrity: `Adv_ID` Parsing
- Individual image records link to advertisements via an explicit string split convention:
  $$\text{Adv\_ID} = \text{Image\_ID}.\text{split}("\$\$")[0]$$
- Audit in `IMPPPP.ipynb` (Cell 009) verified that **95.37% of advertisements (235,795 ads)** contain multiple multi-angle photographs, proving high relational integrity (`VERIFIED`).

---

## 3. Viewpoint Taxonomy: 8 Total Views vs. 4 Canonical Views

### 3.1 Total Viewpoint Frequencies (1,451,784 Records)

| Orientation Angle | View Name | Image Frequency | Frequency Share | Role in AutoValue |
| :---: | :--- | :---: | :---: | :--- |
| **$0^\circ$** | **Direct Front** | **240,502** | 16.57% | **Canonical View 1: Frontal Perimeter** |
| $45^\circ$ | Front-Left Corner | 139,809 | 9.63% | Non-orthogonal auxiliary view |
| **$90^\circ$** | **Direct Side-Left** | **195,258** | 13.45% | **Canonical View 2: Left Profile** |
| $135^\circ$ | Rear-Left Corner | 135,978 | 9.37% | Non-orthogonal auxiliary view |
| **$180^\circ$** | **Direct Rear** | **231,846** | 15.97% | **Canonical View 3: Rear Perimeter** |
| $225^\circ$ | Rear-Right Corner | 213,731 | 14.72% | Non-orthogonal auxiliary view |
| **$270^\circ$** | **Direct Side-Right** | **142,285** | 9.80% | **Canonical View 4: Right Profile** |
| $315^\circ$ | Front-Right Corner | 143,128 | 9.86% | Non-orthogonal auxiliary view |

### 3.2 Distinction Between 8-View Dataset and 4-View System
- The raw DVM-CAR dataset classifies vehicles into **8 azimuthal directions** spaced at $45^\circ$ intervals.
- The proposed AutoValue multi-image inspection system selects **exactly 4 orthogonal canonical views**:
  1. Front ($0^\circ$)
  2. Side-Left ($90^\circ$)
  3. Rear ($180^\circ$)
  4. Side-Right ($270^\circ$)
- **Rationale for 4 Views:** Four orthogonal perspectives provide non-redundant $360^\circ$ perimeter coverage of all external sheet metal, glass, and lighting, minimizing input image upload friction and computational latency for the user while preventing diagonal geometric distortion.

### 3.3 Four-View Cohort Identification (`IMPPPP.ipynb`, Cell 016)
- Merging the 1.45M image table with the 247k ad table reveals:
  - Exactly **55,593 advertisements** feature all 4 orthogonal canonical views.
  - Exactly **55,429 ads** have non-null, valid numeric prices.
- **Finding:** This 55.4k cohort represents a verified visual blueprint for canonical multi-view automotive assessment (`VERIFIED`).

---

## 4. Extraction Bottlenecks & Missing Image Files

In `IMPPPP.ipynb` (Cells 039–054), direct extraction of the 221,716 target images from the remote Figshare zip archive (`files/34792453`) encountered severe infrastructure bottlenecks:
1. **Figshare Stream Block:** Direct HTTP streaming failed with `HTTP 400 Bad Request` due to anti-scraping token requirements.
2. **CDN Latency:** The remote zip archive contains **1,485,931 total files**. Reading file headers across Cloudflare R2 via `remotezip` required hundreds of HTTP range requests, causing I/O timeouts in Colab.
3. **Colab Storage Limit:** Downloading and uncompressing the 221k target images requires $>150\text{ GB}$ of high-speed local disk, far exceeding standard Colab runtime limits.
4. **Resolution Implemented:** `IMPPPP.ipynb` generated `master_image_manifest.csv` containing image URLs and batch mappings (`batch_00000.csv` to `batch_00005.csv`), deferring full bulk image download while preserving full programmatic access.

---

## 5. Macroeconomic Audit & Indian Price Predictor Exclusion

A primary integrity question is whether DVM-CAR pricing data can be combined with CarDekho to build a unified model.

### 5.1 Currency & Price Discrepancy
- **Currency:** British Pounds (£ GBP).
- **Price Distribution (55,429 four-view ads):**
  - Mean Price: **£ 10,198.67** (~₹ 1,080,000)
  - Median Price: **£ 7,290.00** (~₹ 770,000)
  - Min: £ 100 | Max: £ 589,990
- Applying arbitrary currency conversion rates (e.g. £1 = ₹105) does not account for the radical structural differences in vehicle taxation, import duties, depreciation velocity, and labor costs between the UK and India.

### 5.2 Fleet Composition Mismatch
- The dominant manufacturers in DVM-CAR are Western European:
  - Ford (6,259), Vauxhall (6,018), Volkswagen (4,512), BMW (3,890), Audi (3,412), Peugeot (2,890).
- In India, Maruti Suzuki (32.4% of CarDekho) and Tata Motors have negligible presence in DVM-CAR.
- Vauxhall models (Corsa, Astra, Insignia) have zero market presence in India.

### 5.3 Audit Ruling
**DVM-CAR pricing records are strictly prohibited from all AutoValue price prediction pipelines.** Co-mingling the two datasets would corrupt the CatBoost model with severe covariate shift and invalid macroeconomic assumptions (`VERIFIED`). DVM-CAR is approved solely as a reference repository for multi-view vehicle visual geometry.
