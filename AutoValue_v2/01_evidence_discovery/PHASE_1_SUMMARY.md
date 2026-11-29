# AutoValue v2 — Phase 1: Master Research & Evidence Discovery Summary

**Phase:** Phase 1 — Master Research and Evidence Discovery  
**Status:** **100% COMPLETE & VERIFIED**  
**Delivery Date:** November 26, 2026  
**Master Evidence Notebook Audited:** `IMPPPP.ipynb` (151 Cells, 18.58 MB)  
**Related Experiment Notebooks Audited:**  
- `AutoValue_Exp1_Price_Model_Comparison.ipynb` (32 Cells)
- `AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb` (20 Cells)
- `AutoValue_Exp2_PostRun_Diagnostics.ipynb` (20 Cells)  
**Delivered Evidence Artifacts:**
1. [`MASTER_NOTEBOOK_ANALYSIS.md`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/MASTER_NOTEBOOK_ANALYSIS.md)
2. [`PRICE_RESEARCH_HISTORY.md`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/PRICE_RESEARCH_HISTORY.md)
3. [`DAMAGE_DETECTION_RESEARCH.md`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/DAMAGE_DETECTION_RESEARCH.md)
4. [`DVM_CAR_RESEARCH.md`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/DVM_CAR_RESEARCH.md)
5. [`OTHER_COMPONENTS_RESEARCH.md`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/OTHER_COMPONENTS_RESEARCH.md)
6. [`MASTER_EVIDENCE_INDEX.csv`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/MASTER_EVIDENCE_INDEX.csv)
7. [`PHASE_1_SUMMARY.md`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/PHASE_1_SUMMARY.md)

---

## 1. Executive Summary & Accomplishments

Phase 1 reconstructed, audited, and cataloged the complete experimental history of the AutoValue project. Rather than making ad-hoc fixes to unstable demonstration scripts, this phase extracted the ground-truth scientific foundation of the project directly from the 151 cells of `IMPPPP.ipynb` and its associated research notebooks.

```mermaid
mindmap
  root((AutoValue v2<br>Phase 1 Evidence))
    Tabular Pricing Engine
      Champion CatBoost Regressor
      11 Engineered Features
      Target log1p / expm1 Invariance
      MAE: ₹ 88,527 | R²: 0.9527 | Median Err: 8%
      Discrepancy in Exp2 Resolved
    Computer Vision Perception
      YOLO11s Baseline on CarDD
      6 Damage Classes
      mAP50: 0.589 | A100 GPU Run
      Strict Class Validator Established
      Multi-Image Duplicate De-duplication
    Multi-View Dataset Evaluation
      DVM-CAR: 1.45M Images, 247k Ads
      55,593 Canonical 4-View Ads
      UK Market Excluded from Pricing
      Approved for Reference Retrieval
    Auxiliary Systems & Governance
      Sightengine Deepfake / AI Screening
      Strict 3-Tier Valuation Governance
      Zero-Price Fabrication Mandate
      Physical Boundary Validation
      Gemini Flash Narrative Assistant
```

---

## 2. Inventory of Project Assets & Status

Every artifact referenced in the research history has been cryptographically cataloged in [`MASTER_EVIDENCE_INDEX.csv`](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/01_evidence_discovery/MASTER_EVIDENCE_INDEX.csv). The inventory is classified into four operational storage tiers:

| Component / File Path | Storage Category | Status & Availability | Operational Role in v2 |
| :--- | :---: | :---: | :--- |
| `IMPPPP.ipynb` (18.58 MB) | `LOCAL_ACCESSIBLE` | Preserved Unmodified | Master research evidence baseline |
| `catboost_price_model.pkl` (2.81 MB) | `LOCAL_ACCESSIBLE` | SHA-256 Verified (`0191ad31...`) | Production Tier 1 Undamaged Base Pricing Engine |
| `cardekho_dataset.csv` (~1.4 MB) | `LOCAL_ACCESSIBLE` | Verified in root workspace | Tabular training and cross-validation data |
| `AutoValue_Exp1_Price_Model_Comparison.ipynb` | `LOCAL_ACCESSIBLE` | Audited in workspace | Reference: 7-model pricing benchmark |
| `AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb`| `LOCAL_ACCESSIBLE` | Audited in workspace | Reference: 5-fold CV & ensemble development |
| `AutoValue_Exp2_PostRun_Diagnostics.ipynb` | `LOCAL_ACCESSIBLE` | Audited in workspace | Reference: 6-part outlier & residual diagnostics |
| `models/best.pt` (Local 18.42 MB) | `LOCAL_ACCESSIBLE` | Rejected by Validator (`85a76fe...`)| 80 COCO classes; placeholder to be replaced |
| CarDD YOLO Checkpoint `best.pt` (18.28 MB) | `DRIVE_PATH_REFERENCE` | Verified in Drive logs (`dacbca4...`) | Authentic 6-class CarDD weights |
| `CarDD_release.zip` (5.63 GB) | `DRIVE_PATH_REFERENCE` | Verified in Colab Drive | Authoritative damage dataset archive |
| DVM-CAR `tables_V2.0.zip` (184 MB) | `COLAB_ACCESSIBLE` | Verified in Colab environment | Multi-view relational metadata tables |
| `authenticity_experiment_results.csv` | `COLAB_ACCESSIBLE` | Exported in Colab Drive | Sightengine AI generation benchmark scores |

---

## 3. Reconciliation of Useful vs. Conflicting Research Results

A primary objective of Phase 1 was resolving conflicting findings across experiments. Three major reconciliations were achieved:

### 3.1 Pricing: Pure CatBoost vs. Hybrid Ensembles
- **Historical Tension:** Experiment 2 attempted to beat CatBoost with an XGBoost+CatBoost ensemble and Stacking Meta-Learner, but the held-out test RMSE jumped from ₹ 230k to ₹ 574k.
- **Diagnostic Resolution:** `AutoValue_Exp2_PostRun_Diagnostics.ipynb` proved that just 5 extreme luxury vehicles ($> ₹ 50\text{ Lakh}$) caused 61.4% of the squared error. For 99.8% of consumer vehicles, the model achieves a median percentage error under 8.5%.
- **V2 Strategy:** The negligible accuracy gain of the ensemble (test MAE ₹ 88.4k vs ₹ 88.5k) does not justify deploying two heavy gradient-boosted trees and stacking layers. **Pure CatBoost is designated the sole production pricing engine for v2.**

### 3.2 Geographic Markets: Indian CarDekho vs. UK DVM-CAR
- **Historical Tension:** Initial project aims considered merging DVM-CAR with CarDekho to build a multimodal pricing pipeline.
- **Resolution:** DVM-CAR is exclusively UK-based (£ GBP, Vauxhall/Ford/UK models, right-hand drive, European depreciation). Co-mingling it with Indian INR CarDekho data corrupts valuation.
- **V2 Strategy:** DVM-CAR is strictly excluded from price modeling and preserved only as a visual reference schema for multi-angle vehicle views.

### 3.3 Vision Checkpoint: Drive Weights vs. Local Weights
- **Historical Tension:** The local workspace contained `models/best.pt` which produced bizarre detections or failed pre-flight tests.
- **Resolution:** SHA-256 analysis revealed local `best.pt` contains 80 generic COCO classes (`person`, `car`, etc.). The genuine 6-class CarDD checkpoint resides in Google Drive.
- **V2 Strategy:** Strict class validation (`validate_yolo_cardd_classes`) guarantees that only models with the exact 6 CarDD defect classes can be initialized.

---

## 4. Key Gaps & Strategic Directives for Phase 2

With evidence fully discovered and audited, Phase 2 (**Architecture & Foundation Design**) must address the following structural gaps:

1. **Decoupled Architecture:** Move away from monolithic Colab notebooks toward modular, testable backend services:
   - `PricingService` (CatBoost pipeline + boundary guards)
   - `DamagePerceptionService` (YOLO11s inference + coordinate normalization)
   - `GovernanceService` (Traceable catalog + 3-tier price range calculations)
   - `DeDuplicationService` (Intra-image and cross-image candidate matching)
   - `AppraisalNarrativeService` (Google Gen AI SDK with zero-hallucination prompts)
2. **Deterministic Schemas & Data Contracts:** Establish formal Pydantic / dataclass schemas for vehicle specifications, perception inputs/outputs, defect inventories, and final appraisal reports.
3. **Hardware-Agnostic Execution:** Ensure all services run seamlessly on local CPU environments, Docker containers, and GPU-accelerated cloud runtimes.
4. **Verification Test Harness:** Establish automated pytest suites enforcing 100% boundary check coverage, non-fabrication compliance, and deterministic pricing.

---

## 5. Phase 1 Deliverables Summary

| Deliverable File | Target Path | Content Description |
| :--- | :--- | :--- |
| **Deliverable 1** | `01_evidence_discovery/MASTER_NOTEBOOK_ANALYSIS.md` | Granular 151-cell semantic analysis of `IMPPPP.ipynb` across 4 research tracks. |
| **Deliverable 2** | `01_evidence_discovery/PRICE_RESEARCH_HISTORY.md` | Comprehensive comparison of 7 pricing models, ensembles, and outlier diagnostics. |
| **Deliverable 3** | `01_evidence_discovery/DAMAGE_DETECTION_RESEARCH.md` | Provenance of CarDD, YOLO11s metrics (mAP50: 0.589), classes, and duplicate logic. |
| **Deliverable 4** | `01_evidence_discovery/DVM_CAR_RESEARCH.md` | Ingestion, 1.45M image viewpoint frequencies, 4-view filtering, and UK market analysis. |
| **Deliverable 5** | `01_evidence_discovery/OTHER_COMPONENTS_RESEARCH.md` | Sightengine testing, 3-tier governance, CarDekho boundaries, and Gemini integration. |
| **Deliverable 6** | `01_evidence_discovery/MASTER_EVIDENCE_INDEX.csv` | Cryptographic catalog of 24 artifacts with sizes, SHA-256 hashes, and storage tiers. |
| **Deliverable 7** | `01_evidence_discovery/PHASE_1_SUMMARY.md` | High-level synthesis, asset inventory, resolved conflicts, and Phase 2 directives. |

---

## 6. Phase Approval & Gate Sign-off

Phase 1 has successfully met all evidentiary, architectural, and audit requirements. No source research notebooks or model checkpoints were modified.

**Status:** **PHASE 1 COMPLETE — AWAITING USER APPROVAL TO BEGIN PHASE 2.**
