# 🚗 AutoValue: Multimodal AI Used-Car Valuation & Damage Assessment System
### Academic B.Tech Capstone Research Project & Interactive Demonstration

[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11-blue.svg)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.14%2B-ee4c2c.svg)](https://pytorch.org/)
[![CatBoost](https://img.shields.io/badge/CatBoost-1.2%2B-ffcc00.svg)](https://catboost.ai/)
[![Ultralytics](https://img.shields.io/badge/Ultralytics-YOLO11s-0055ff.svg)](https://github.com/ultralytics/ultralytics)
[![Gradio](https://img.shields.io/badge/Gradio-4.44.1-orange.svg)](https://gradio.app/)
[![License: Academic Research](https://img.shields.io/badge/License-Academic%20Research-green.svg)](#)

---

## 📌 Executive Overview

**AutoValue** is an end-to-end multimodal machine learning system designed to provide objective, explainable, and scientifically governed valuations for the Indian pre-owned automobile market.

The system combines:
1. **Computer Vision Damage Perception Engine (YOLO11s):** Trained on the CarDD benchmark to detect physical outer-body damage across **exactly 6 canonical classes**: `dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, and `tire_flat`.
2. **Tabular Market Valuation Pipeline (CatBoost Regressor):** Trained on 15,402 verified CarDekho real-world Indian pre-owned vehicle transactions across 11 core vehicle specifications.
3. **Transparent Duplicate Candidate Review:** Cross-image candidate matching identifying multi-view duplicates based on class agreement and geometric similarity, without automatic deletion.
4. **Traceable Valuation Governance & AI Audit (xAI Grok):** Enforces a strict 3-tier valuation separation with zero price fabrication.

```mermaid
flowchart TD
    subgraph Inputs["1. Multimodal Inputs"]
        A["Vehicle Photographs<br/>(Front, Rear, Sides, Details)"]
        B["11 Specifications<br/>(Brand, Model, Age, KM, etc.)"]
    end

    subgraph Perception["2. Perception & Base Valuation"]
        A --> C["YOLO11s Vision Model<br/>(Exact 6 CarDD Classes)"]
        B --> D["CatBoost Regressor Pipeline<br/>(11 Features, 15k+ Records)"]
        C --> E["Raw Bounding Boxes & Confidence"]
        D --> F["Tier 1: Intact Market Base Price (₹)"]
    end

    subgraph Review["3. Human-in-the-Loop Review"]
        E --> G["Transparent Duplicate Matching<br/>- IoU Overlap Analysis<br/>- Cross-View Aspect Consistency"]
        G --> H["Interactive Defect Checklist<br/>- Select All Confirmed<br/>- Resolve Duplicates (Keep Primaries)<br/>- Reject All False Positives"]
        H --> I["Confirmed Unique Defects"]
    end

    subgraph Governance["4. Governed Tier 3 Range"]
        F --> J["Indicative Valuation Engine"]
        I --> J
        J --> K{"Traceable Workshop<br/>Rate Card Present?"}
        K -- "No (Standard)" --> L["Tier 3: 'Repair estimate unavailable'<br/>(Zero Price Fabrication Enforced)"]
        K -- "Yes (Empirical)" --> M["Tier 3: Indicative Repair Offset Range (₹)"]
    end

    subgraph Audit["5. Narrative Explanation"]
        F --> N["xAI Grok Auditor<br/>(Colab Secrets / Standby)"]
        I --> N
        L --> N
        N --> O["Executive Appraisal Report (Markdown)"]
    end
```

---

## 🏛️ Core Architectural Tiers & Governance Rules

| Tier | Component | Function | Governance & Non-Fabrication Rule |
| :--- | :--- | :--- | :--- |
| **Tier 1** | **CatBoost Regressor** | Predicts intact market price in INR (₹) from 11 verified specifications. | Evaluated purely on statistical vehicle market baseline. Assumes clean, intact condition. Target trained as $\ln(1 + \text{selling\_price})$ and inverted via `np.expm1()`. |
| **Tier 2** | **YOLO11s Perception Log** | Visual damage detection across uploaded photographs. | Raw detections are presented with IDs (`DET-001`), confidence, and coordinates. Candidate duplicates across views are explicitly flagged (`[⚠️ POTENTIAL DUPLICATE]`). No automatic deletions. |
| **Tier 3** | **Indicative Repair Range** | Calculates physical repair cost offset. | **Zero Price Fabrication Rule:** Requires traceable empirical workshop rate cards (source, date, region, component). If absent, status is strictly `Repair estimate unavailable`. Speculative depreciation is prohibited. |
| **Audit** | **Grok AI Assistant** | Generates narrative explanation reports. | Uses xAI API (`grok-beta`). Accessed strictly via Colab Secrets (`XAI_API_KEY`) or environment variables. Gracefully enters standby if unconfigured. |

---

## 🔍 Strict YOLO CarDD Class Validation

The application strictly verifies that the loaded YOLO model contains **EXACTLY** the six expected CarDD classes:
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
- **Normalization:** Lowercases, trims whitespace, and normalizes spaces/hyphens to underscores.
- **No Subset Validation:** Any model missing expected classes, containing extra classes (e.g. COCO 80 classes), or containing unexpected labels is rejected immediately.
- **Generic Weights Rejection:** A generic baseline model (e.g. `yolo11s.pt` with 80 COCO classes) will trigger an integrity alert and will not be loaded as a substitute.

---

## 📂 Repository & Artifact Structure

```text
auto/
├── AutoValue_Demo.ipynb       # Primary interactive demonstration notebook (Colab & Local)
├── app.py                     # Standalone Gradio web application script
├── README.md                  # Comprehensive engineering & setup guide
├── models/                    # Model storage directory
│   ├── catboost_price_model.pkl   # CatBoost Pipeline (2.81 MB, SHA-256: 0191ad31...)
│   └── best.pt                    # Target path for CarDD checkpoint
└── sample_images/             # Real automobile photographs for unit testing & preflight
    ├── sample_car_view1.jpg
    ├── sample_car_view2.jpg
    └── sample_car_view3.jpg
```

### Artifact Authenticity Status

| Artifact | Location | Authenticity Status |
| :--- | :--- | :--- |
| **CatBoost Model** | `models/catboost_price_model.pkl` | **AUTHENTIC & VERIFIED** (2.81 MB, SHA-256: `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`) |
| **Original CarDD YOLO11s** | Google Drive: `/content/drive/MyDrive/AutoValue_India/CarDD/.../best.pt` | **AUTHENTIC ON DRIVE** (18.28 MB, 6 CarDD classes) |
| **Local `models/best.pt`** | `models/best.pt` | **GENERIC COCO QUARANTINED** (18.42 MB, SHA-256: `85a76fe8...`) — Rejected by class validator |

---

## 🚀 Execution Environments

### Environment A: Google Colab (Recommended)

1. Open Google Colab and upload [`AutoValue_Demo.ipynb`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_Demo.ipynb).
2. Connect to a GPU runtime (`Runtime` > `Change runtime type` > Select **T4 GPU**).
3. Ensure your Google Drive contains the `AutoValue_India` directory. Cell 3 will mount `/content/drive` and resolve the original 18.28 MB CarDD checkpoint and CatBoost pipeline.
4. (Optional) In Colab Secrets (🔑), add `XAI_API_KEY` with Notebook access enabled for Grok narrative appraisals.
5. Run all cells (`Runtime` > `Run all`).

---

### Environment B: Local Standalone Setup

1. Copy the genuine CarDD `best.pt` (18.28 MB) from Google Drive into `models/best.pt`.
2. Install dependencies:
   ```powershell
   pip install "huggingface_hub<0.26" "ultralytics>=8.3.0,<8.5.0" "catboost>=1.2.0" "scikit-learn>=1.3.0,<1.6.0" "gradio>=4.40.0,<5.0.0" "openai>=1.30.0" "joblib>=1.3.0" "pillow>=10.0.0"
   ```
3. Run the application:
   ```powershell
   python app.py
   ```
4. Navigate to `http://127.0.0.1:7860`.
