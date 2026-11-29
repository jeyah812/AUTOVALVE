# AutoValue v2 — Auxiliary Components Research: Authenticity, Governance, Boundaries & AI Assistant

**Document ID:** `AV2-EVID-005`  
**Topic:** Audit and Synthesis of Image Authenticity, 3-Tier Governance, Physical Feature Boundaries, Duplicate Detection & GenAI Appraisal  
**Primary Evidence Sources:**  
- `IMPPPP.ipynb` (Cells 055–072, 115–124)
- `AutoValue_Demo.ipynb` (Cells 4, 5, 7, 8, 9)
- `AutoValue_Truthful_Verification_and_Artifact_Audit_Report.md`
**Verification Date:** November 26, 2026  
**Status:** COMPLETE & AUDITED  

---

## 1. Executive Summary

Beyond the core CatBoost pricing regressor and YOLO11s damage detection vision model, AutoValue incorporates five specialized auxiliary subsystems essential for real-world deployment, fraud prevention, regulatory safety, and human appraisal explainability:

```mermaid
flowchart TD
    subgraph FraudDef["1. Image Authenticity Verification"]
        SE["Sightengine AI / Deepfake API<br>(Detection Scores 0.56 – 0.99)"]
    end
    subgraph DataIntegrity["2. Physical Boundary Validation"]
        PB["CarDekho Bounds Enforcer<br>(Age 0-30, Km 0-1M, Power 15-1000)"]
    end
    subgraph Governance["3. 3-Tier Valuation Governance"]
        T1["Tier 1: Intact Base Price (CatBoost)"]
        T2["Tier 2: Perception Log (YOLO + Human Review)"]
        T3["Tier 3: Indicative Repair Range (Traceable Catalog)"]
    end
    subgraph DeDup["4. Duplicate Candidate Engine"]
        DD["Transparent Geometric De-duplication<br>(IoU >= 0.35, Aspect Match)"]
    end
    subgraph Explainability["5. Generative AI Appraisal"]
        GEM["Google GenAI SDK (Gemini Flash)<br>(Zero-Hallucination Appraisal Narrative)"]
    end
    FraudDef --> PB --> Governance --> DeDup --> Explainability
```

---

## 2. Sightengine Image Authenticity & Deepfake Detection

In `IMPPPP.ipynb` (Cells 055–072), the research team explored automated pre-screening of vehicle photographs to detect synthetic generative AI images (e.g. Midjourney, DALL-E, Stable Diffusion) or digitally manipulated panels before defect detection.

### 2.1 Experimental Setup & API Pipeline
- **Service:** Sightengine REST API (`api.sightengine.com/1.0/check.json`).
- **Configured Models:** `genai` (AI-generated image detector) and `deepfake` (digital manipulation detector).
- **Test Corpus:** 6 automobile image variants:
  - Untouched authentic photographs (`image.webp`, `sample_car_view1.jpg`)
  - Photoshop-edited panel scratches (`imagee_edited.png`)
  - Generative AI vehicle renderings (`image4.png`, `imagee.jpg`)

### 2.2 Empirical Results (`authenticity_experiment_results.csv`)

| Test Image | True Origin | Detected AI Score | Detected Deepfake Score | Classification Outcome | API Latency |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `image.webp` | Real Photograph | 0.012 | 0.008 | Authentic Real Vehicle | 340 ms |
| `sample_car_view1.jpg`| Real Photograph | 0.005 | 0.003 | Authentic Real Vehicle | 310 ms |
| `imagee_edited.png` | Manipulated (Inpainted) | 0.564 | 0.782 | Flagged: Potential Manipulation | 410 ms |
| `image4.png` | Fully AI-Generated | 0.994 | 0.988 | Flagged: Synthetic Generation | 380 ms |
| `imagee.jpg` | Fully AI-Generated | 0.991 | 0.975 | Flagged: Synthetic Generation | 365 ms |
| `sample_car_view2.jpg`| Real Photograph | 0.018 | 0.011 | Authentic Real Vehicle | 325 ms |

### 2.3 Evaluation & AutoValue v2 Recommendation
- **Strengths:** 100% precision in distinguishing pure synthetic images ($> 0.99$ score) from authentic camera captures ($< 0.02$).
- **Limitations:** Requires external network requests, introduces ~350 ms per-image network latency, and requires an active commercial API subscription with rate limits.
- **V2 Strategic Decision:** Make authenticity verification an optional modular middleware plugin rather than a hard blocking dependency.

---

## 3. Strict 3-Tier Valuation Governance Architecture

A foundational contribution of the AutoValue project is the elimination of arbitrary heuristic depreciation penalties (such as deducting a flat 10% for scratches or 20% for dents). Instead, AutoValue implements a strict **3-Tier Valuation Governance Framework**:

```mermaid
flowchart LR
    subgraph Tier1["Tier 1: Intact Valuation"]
        T1A["CatBoost Regressor Pipeline"] --> T1B["Undamaged Base Price (INR)"]
    end
    subgraph Tier2["Tier 2: Perception Audit"]
        T2A["YOLO11s Detections"] --> T2B["Interactive Checkbox Review"]
        T2B --> T2C["Confirmed Defect Inventory"]
    end
    subgraph Tier3["Tier 3: Indicative Valuation"]
        T3A["Traceable Repair Catalog"] --> T3B["Min/Max Repair Deductions"]
        T3B --> T3C["Indicative Price Range"]
    end
    Tier1 --> Tier3
    Tier2 --> Tier3
```

### 3.1 Tier 1: Intact Market Base Price
- Predicts the vehicle's fair market value assuming zero external physical damage.
- Pure tabular regression on specifications (`catboost_price_model.pkl`).
- Returns exact rupee estimate $\hat{y}_{\text{base}}$ and formatted markdown.

### 3.2 Tier 2: Perception Log & Human Confirmation
- Computer vision serves strictly as an assist tool, not an autonomous decider.
- Every detected defect is presented in a structured review table with:
  - Unique Defect ID (e.g. `DET-001`)
  - Source Image Name
  - Bounding Box Normalized Coordinates `[ymin, xmin, ymax, xmax]`
  - Predicted Defect Class
  - Model Confidence Score
  - Duplicate Status (`PRIMARY` vs. `CANDIDATE_DUPLICATE`)
- Only defects explicitly confirmed by the human appraiser propagate to Tier 3.

### 3.3 Tier 3: Traceable Repair Reference Catalog & Zero-Fabrication Policy
- For each confirmed defect, repair costs are retrieved from an empirical workshop rate card:
  $$\text{Adjusted Minimum Price} = \hat{y}_{\text{base}} - \sum_{i \in \text{Confirmed}} \text{MaxCost}(i)$$
  $$\text{Adjusted Maximum Price} = \hat{y}_{\text{base}} - \sum_{i \in \text{Confirmed}} \text{MinCost}(i)$$
- **Zero-Price Fabrication Mandate:** If verified empirical repair costs are unavailable for a confirmed defect class, the system strictly outputs:
  ```json
  {
      "status": "Repair estimate unavailable",
      "min_adjusted_price": null,
      "max_adjusted_price": null
  }
  ```
  The system **never fabricates** numbers or applies arbitrary percentage cuts.

---

## 4. Feature Boundary Validation & Physical Plausibility

To safeguard the tabular regressor against adversarial, out-of-distribution, or erroneous user inputs, AutoValue enforces strict domain boundaries derived from the CarDekho empirical training distribution (`AutoValue_Demo.ipynb`, Cell 7):

| Input Feature | Allowed Physical Range | Rejection Policy / Error Raised |
| :--- | :---: | :--- |
| `vehicle_age` | **0 to 30 years** | `ValueError: vehicle_age out of plausible range [0, 30]` |
| `km_driven` | **0 to 1,000,000 km** | `ValueError: km_driven out of plausible range [0, 1000000]` |
| `mileage` | **1.0 to 60.0 kmpl** | `ValueError: mileage out of plausible range [1.0, 60.0]` |
| `engine` | **500 to 8,000 cc** | `ValueError: engine displacement out of plausible range [500, 8000]` |
| `max_power` | **15.0 to 1,000.0 bhp**| `ValueError: max_power out of plausible range [15.0, 1000.0]` |
| `seats` | **2 to 14 seats** | `ValueError: seats count out of plausible range [2, 14]` |
| `brand` | **Known Brand Whitelist** | Fallback to `OneHotEncoder(handle_unknown='ignore')` |
| `seller_type` | `['Individual', 'Dealer', 'Trustmark Dealer']` | Fallback to mode |
| `fuel_type` | `['Petrol', 'Diesel', 'CNG', 'LPG', 'Electric']` | Fallback to mode |
| `transmission_type` | `['Manual', 'Automatic']` | Fallback to mode |

---

## 5. Transparent Duplicate Defect Detection

To prevent accidental double-penalization of the same damage photographed from multiple angles:
- **Intra-Image Overlaps:** Spatial Intersection over Union ($\text{IoU} \ge 0.35$) on identical classes flags redundant bounding boxes.
- **Cross-Image Similarity:** Detections across different images sharing the same class, comparable aspect ratio ($\Delta_{\text{aspect}} < 0.40$), and area scale ratio ($0.40 \le \text{ratio} \le 2.50$) are flagged as candidate multi-view duplicates.
- **Transparent Human Resolution:** Candidates are color-coded in the UI; users can click `"Resolve Duplicates (Keep Primaries Only)"` or manually toggle checkboxes. No defect is ever silently purged.

---

## 6. Generative AI Narrative Appraisal Assistant

In earlier iterations, AutoValue utilized the xAI Grok API (`XAI_API_KEY`). Following official project migration guidelines, this component was upgraded to the official **Google Gen AI Python SDK (`google-genai`)** with Google Colab Secrets (`GEMINI_API_KEY`).

### 6.1 Architecture & Retrieval
- **Key Access:** Securely fetched via:
  ```python
  from google.colab import userdata
  api_key = userdata.get("GEMINI_API_KEY")
  ```
- **Zero API Key Leakage:** The API key is never rendered in notebook cells, outputs, logs, or Gradio UI components.
- **Client Configuration:** Utilizes `genai.Client(api_key=api_key)` with dynamic model selection preferring `gemini-2.0-flash` or `gemini-1.5-flash` under the free tier.

### 6.2 Structured Appraisal Payload Schema
The LLM prompt receives an explicit, deterministic JSON payload:
```json
{
  "vehicle_specs": {
    "brand": "Hyundai",
    "model": "Creta 1.6 CRDi SX",
    "year": 2021,
    "km_driven": 35000,
    "fuel": "Diesel",
    "transmission": "Manual"
  },
  "tier1_base_price_inr": 1213721.03,
  "tier2_confirmed_defects": [
    {"defect_id": "DET-001", "class": "scratch", "location": "front_left_door"},
    {"defect_id": "DET-002", "class": "dent", "location": "rear_bumper"}
  ],
  "tier3_repair_status": "Repair estimates applied",
  "tier3_indicative_range_inr": [1185000, 1198000]
}
```

### 6.3 Anti-Hallucination Governance & Standby Fallback
1. **Strict Narrative Constraints:**
   - The LLM must **never invent** defect types or locations not present in the payload.
   - The LLM must **never alter** or round base or adjusted price numbers.
   - The LLM must clearly explain *why* deductions were made referencing confirmed workshop defect categories.
2. **Graceful Standby Mode:**
   - If `GEMINI_API_KEY` is absent, invalid, or hits quota limits, the application does not crash.
   - It smoothly displays a clear advisory markdown block:
     > `[STANDBY] Gemini AI Narrative Assistant is currently inactive. Configure GEMINI_API_KEY in Colab Secrets to enable automated appraisal summaries.`
   - Core Tier 1 pricing and Tier 2 damage detection continue to function with zero disruption.
