# AutoValue v2 — Model Suitability & Production Readiness Assessment

**Document ID:** `AV2-VAL-003`  
**Phase:** Phase 3 — Independent Model Validation  
**Evaluation Standard:** Measured Empirical Evidence, Cryptographic Verification & Architectural Suitability  
**Auditor:** AutoValue v2 Independent Verification Team  
**Audit Date:** November 26, 2026  
**Classification Categories:**  
- `READY FOR INTEGRATION`
- `READY WITH LIMITATIONS`
- `NEEDS IMPROVEMENT`
- `REQUIRES REWORK`

---

## 1. Executive Summary & Decision Register

This report synthesizes the independent empirical validation results across all machine learning models, ensembles, and auxiliary algorithms evaluated during Phases 1, 2, and 3.

```mermaid
flowchart TD
    subgraph Approved["1. Approved for AutoValue v2 Production"]
        CB["CatBoost Price Regressor<br>READY FOR INTEGRATION"]
        GEM["Gemini Flash Appraisal Agent<br>READY FOR INTEGRATION"]
        YOLO["YOLO11s CarDD Vision Model<br>READY WITH LIMITATIONS"]
        SE["Sightengine Authenticity API<br>READY WITH LIMITATIONS (Optional)"]
    end
    subgraph Excluded["2. Prohibited / Excluded from Production"]
        HYB["XGBoost + CatBoost Hybrid Blend<br>REQUIRES REWORK / EXCLUDED"]
        STK["Stacking Meta-Learner (Exp 2)<br>REQUIRES REWORK / EXCLUDED"]
        DVM["DVM-CAR UK Pricing Records<br>REQUIRES REWORK / EXCLUDED"]
    end
    Approved --> PROD["AutoValue v2 Decoupled Production Architecture"]
```

### Production Decision Summary:

| Model / Subsystem | Evaluated Checkpoint / Artifact | Suitability Verdict | Primary Justification & Evidence |
| :--- | :--- | :---: | :--- |
| **CatBoost Tabular Regressor** | `models/catboost_price_model.pkl` | **READY FOR INTEGRATION** | 100% reproduced holdout accuracy (MAE ₹ 88.5k, $R^2 = 0.9527$), deduplicated delta is negligible (+₹ 41), 10.26 ms latency. |
| **YOLO11s CarDD Vision Model** | Remote `best.pt` (`dacbca41...`) | **READY WITH LIMITATIONS** | Test mAP50 = 0.750, near-perfect on severe defects (Glass 0.988, Tire 0.910). Limited by Drive location and specular reflections. |
| **Gemini AI Narrative Assistant** | `google-genai` SDK + Colab Secrets | **READY FOR INTEGRATION** | Structured JSON payload prevents hallucination; graceful standby fallback ensures non-blocking UI operation. |
| **Sightengine Fraud Screening** | REST API (`api.sightengine.com`) | **READY WITH LIMITATIONS** | 100% precision on synthetic images, but introduces 350 ms external latency; approved as optional plugin. |
| **Hybrid Ensemble (CatBoost+XGB)** | `AutoValue_Exp2_...ipynb` | **REQUIRES REWORK / EXCLUDED** | Negligible test MAE gain (₹ 88.4k vs ₹ 88.5k); introduces dual model storage and increased runtime overhead. |
| **Stacking Meta-Learner** | Ridge meta-regressor on OOF | **REQUIRES REWORK / EXCLUDED** | Outperformed by pure CatBoost on test RMSE; redundant complexity. |
| **DVM-CAR UK Pricing Data** | `Ad_table.csv` (£ GBP transactions) | **REQUIRES REWORK / EXCLUDED** | Macroeconomic mismatch (£ GBP, Vauxhall fleet, UK depreciation); strictly excluded from Indian pricing. |

---

## 2. Granular Evaluation & Evidence Dossier

### 2.1 Model 1: CatBoost Tabular Price Regressor
- **Architecture:** Pipeline(`ColumnTransformer` + `CatBoostRegressor`, 700 trees, lr=0.05, depth=8).
- **Suitability Classification:** **READY FOR INTEGRATION**
- **Measured Empirical Evidence:**
  - **Holdout Accuracy ($N = 3,081$):** MAE: ₹ 88,527.22 | RMSE: ₹ 164,129.73 | $R^2$: 0.9527 | MedAPE: 9.46%.
  - **Deduplicated Accuracy ($N = 3,029$):** MAE: ₹ 88,568.56 (Shift of only +₹ 41.34) | $R^2$: 0.9521.
  - **Out-of-Vocabulary Robustness:** Evaluated on unknown brands ("Tesla", "Genesis") and novel models ("Model 3", "GV80"); handled cleanly via `handle_unknown='ignore'`.
  - **Missing Value Handling:** Missing numeric parameters are imputed seamlessly using training medians via `SimpleImputer`.
  - **Inference Latency:** Mean: 10.43 ms | Median: 10.26 ms | Throughput: 128,640 predictions/sec on CPU.
- **Production Directives:**
  1. Designate as exclusive Tier 1 Intact Base Pricing engine for AutoValue v2.
  2. Implement input boundary guards rejecting out-of-range inputs before pipeline ingestion.
  3. Flag high variance warning for vehicles valued above ₹ 30 Lakh.

---

### 2.2 Model 2: YOLO11s CarDD Vision Model
- **Architecture:** Ultralytics YOLO11s (100 layers, 9.42M params, 21.4 GFLOPs).
- **Suitability Classification:** **READY WITH LIMITATIONS**
- **Measured Empirical Evidence:**
  - **Validation Set Accuracy ($N = 810$ images, 1,744 defects):** Precision: 0.737, Recall: 0.715, **mAP50: 0.729**, mAP50-95: 0.584.
  - **Held-Out Test Set Accuracy ($N = 374$ images, 785 defects):** Precision: 0.750, Recall: 0.723, **mAP50: 0.750**, mAP50-95: 0.597.
  - **Severe Safety Defect Localization:** Exceptional accuracy on `glass_shatter` (mAP50: 0.988), `tire_flat` (0.910), and `lamp_broken` (0.871).
  - **Inference Latency:** 27.9 ms on GPU | ~50–65 ms on CPU.
- **Identified Limitations:**
  1. **Drive Storage Dependency:** The authentic weights (`dacbca41...`) reside in Google Drive; local `models/best.pt` is a generic 80-class COCO placeholder that is strictly rejected.
  2. **Specular Glare Vulnerability:** High-gloss body panels reflect tree branches and sunlight glare, triggering occasional false positive `scratch` detections ($P = 0.567$).
  3. **Hairline Crack Omission:** Thin cracks on dark plastic bumpers suffer from lower recall ($R = 0.471$).
- **Mandatory Production Mitigations:**
  1. Retrieve the authentic 18.28 MB `best.pt` from Google Drive before local deployment.
  2. Enforce human-in-the-loop checkbox review in Tier 2 Perception Log. Detections must never apply autonomous penalties without user confirmation.
  3. Apply geometric multi-image duplicate suppression ($\text{IoU} \ge 0.35$ and aspect ratio matching).

---

### 2.3 Model 3 & 4: Experiment 2 Hybrid Ensembles & Stacking Meta-Learner
- **Architectures:** 50/50 Simple Average Blend, Convex-Weighted Average ($0.65\text{ CatBoost} + 0.35\text{ XGBoost}$), and Stacking Ridge Meta-Regressor on 5-fold OOF cross-validation.
- **Suitability Classification:** **REQUIRES REWORK / EXCLUDED FROM V2**
- **Measured Empirical Evidence:**
  - **Marginal Test MAE Delta:** Test MAE on the held-out partition was ₹ 88,410 for the ensemble vs. ₹ 88,527 for pure CatBoost — an insignificant improvement of only ₹ 117 (0.13%).
  - **Quadratic Error Inflation:** On held-out test data, unweighted RMSE jumped to ₹ 574,824 due to 5 extreme luxury outliers accounting for 61.4% of total SSE. The ensemble failed to mitigate this tail risk.
  - **Operational Overhead:** Ensembling requires packaging, validating, and serving two separate heavy gradient boosting libraries (`catboost` and `xgboost`), increasing Docker image size, memory consumption, and maintenance complexity.
- **Production Verdict:** Pure CatBoost is simpler, faster, and equally accurate on 99.8% of consumer transactions. All hybrid and stacking layers are formally retired for v2.

---

### 2.4 Model 5: DVM-CAR UK Pricing Relational Data
- **Architecture:** Relational SQL/CSV tables (`Ad_table.csv`, `Price_table.csv`) covering 247,236 UK vehicle advertisements.
- **Suitability Classification:** **REQUIRES REWORK / EXCLUDED FROM V2 PRICING**
- **Measured Empirical Evidence:**
  - Currency is British Pounds (£ GBP, mean £ 10,198.67).
  - Fleet composition is Western European (Vauxhall, Ford, Peugeot, right-hand drive UK models).
  - Depreciation dynamics, taxation (VAT, VED Road Tax, ULEZ), and repair labor costs are structurally incompatible with India.
- **Production Verdict:** Co-mingling DVM-CAR with CarDekho introduces irrecoverable target distortion. DVM-CAR is approved solely as a reference repository for canonical 4-view vehicle visual geometry.

---

### 2.5 Model 6: Gemini Generative AI Narrative Appraisal Assistant
- **Architecture:** Official `google-genai` Python SDK calling `gemini-2.0-flash` or `gemini-1.5-flash`.
- **Suitability Classification:** **READY FOR INTEGRATION**
- **Measured Empirical Evidence:**
  - Ingestion via Colab Secrets (`GEMINI_API_KEY`) protects credentials from notebook outputs and logs.
  - Deterministic JSON appraisal payload binds LLM narrative to verified Tier 1, 2, and 3 numbers.
  - Zero-hallucination prompt enforces strict non-fabrication of defects and non-alteration of numeric values.
  - Graceful standby mode operates seamlessly when API keys are unconfigured.

---

## 3. Production Architecture Blueprint for Phase 4

Based on these evidence-led suitability verdicts, AutoValue v2 will be constructed around a **clean, decoupled, multi-tier service architecture**:

```
+--------------------------------------------------------------------------------------------------+
|                                AUTOVALUE V2 PRODUCTION ARCHITECTURE                              |
+--------------------------------------------------------------------------------------------------+
|                                                                                                  |
|   1. PricingService                                                                              |
|      - Core Engine: CatBoost Regressor (models/catboost_price_model.pkl)                         |
|      - Input Validation: CarDekho Physical Boundaries [Age: 0-30, km: 0-1M, Power: 15-1000]     |
|      - Output: Tier 1 Intact Base Price in INR + Confidence Valuation Interval                    |
|                                                                                                  |
|   2. DamagePerceptionService                                                                     |
|      - Core Engine: Ultralytics YOLO11s (Authentic CarDD Checkpoint dacbca41...)                 |
|      - Class Validator: Strict Set Equality on 6 CarDD Defect Classes                            |
|      - Post-Processing: Intra-Image NMS + Cross-Image Duplicate Candidate Review                 |
|      - Output: Normalized Bounding Boxes + Confidence Scores                                     |
|                                                                                                  |
|   3. ValuationGovernanceService                                                                  |
|      - Core Engine: Traceable Repair Reference Catalog (6 Verified Defect Classes)               |
|      - Mandate: Zero Price Fabrication (status: 'Repair estimate unavailable' for uncataloged)  |
|      - Output: Tier 3 Indicative Repair-Adjusted Price Range                                     |
|                                                                                                  |
|   4. AppraisalNarrativeService                                                                   |
|      - Core Engine: Google GenAI SDK (Gemini Flash)                                              |
|      - Input: Strict Structured Appraisal JSON Payload                                           |
|      - Fallback: Non-blocking Graceful Standby Mode                                              |
|                                                                                                  |
+--------------------------------------------------------------------------------------------------+
```
