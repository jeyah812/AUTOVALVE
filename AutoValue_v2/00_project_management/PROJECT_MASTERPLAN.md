# AutoValue v2 — Project Masterplan

## 1. Executive Summary & Objective

**AutoValue v2** represents a disciplined, evidence-led redevelopment of the AutoValue multimodal used-car valuation and damage assessment platform. Rather than building speculative prototypes or discarding previous research, AutoValue v2 systematically recovers, audits, validates, and synthesizes the authentic experimental evidence from `IMPPPP.ipynb`, dedicated experiment notebooks, datasets, and trained model checkpoints.

The primary objective is to engineer a robust, scientifically grounded, leakage-free automotive valuation backend that strictly separates intact market depreciation, computer vision defect perception, and empirical repair cost estimation under transparent governance rules.

---

## 2. Phase-by-Phase Roadmap & Governance Gates

```mermaid
flowchart TD
    P0["Phase 0: Workspace Prep & Reset (ACTIVE)"] --> G0{"Gate 0 Approval"}
    G0 --> P1["Phase 1: Master Evidence Inventory (IMPPPP.ipynb)"]
    P1 --> G1{"Gate 1 Approval"}
    G1 --> P2["Phase 2: Tabular Price Model Audit & Comparison"]
    G1 --> P3["Phase 3: YOLO CarDD Perception Audit"]
    G1 --> P4["Phase 4: DVM-CAR Dataset Investigation"]
    G1 --> P5["Phase 5: Auxiliary Services Audit (Sightengine, Gemini, Repair)"]
    P2 & P3 & P4 & P5 --> P6["Phase 6: Integration Readiness & Schema Alignment"]
    P6 --> G6{"Gate 6 Approval"}
    P6 --> P7["Phase 7: Final Selection & KEEP/REWORK Decisions"]
    P7 --> G7{"Gate 7 Approval"}
    P7 --> P8["Phase 8: Production Backend & Demonstration Build"]
```

---

### Phase 0: Project Reset & Workspace Preparation
- **Objective:** Establish an isolated development workspace (`AutoValue_v2`), verify Python runtime, GPU/CPU availability, locate `IMPPPP.ipynb`, audit storage access (local vs Google Drive), and institute project management controls.
- **Key Deliverables:** Directory hierarchy, `PROJECT_MASTERPLAN.md`, `PROJECT_STATE.md`, `TECHNICAL_DECISIONS.md`, `PHASE_LOG.md`, and `PHASE_0_WORKSPACE_REPORT.md`.
- **Exit Gate:** Verification that original evidence remains completely untouched, environment diagnostics are verified, and user approval is obtained before proceeding.

### Phase 1: Master Evidence Inventory
- **Objective:** Perform a cell-by-cell semantic extraction of `IMPPPP.ipynb` (151 cells) and associated experiment notebooks. Catalogue all referenced dataset paths, model checkpoints, training hyperparameters, evaluation metrics, confusion matrices, and research artifacts.
- **Key Deliverables:** Comprehensive traceability matrix linking research questions to concrete artifact files, SHA-256 fingerprints, and experimental outcomes.
- **Exit Gate:** Complete audit log documenting all available local assets and cataloguing inaccessible remote Google Drive paths.

### Phase 2: Price Prediction Models Deep Audit
- **Objective:** Audit every tabular pricing model explored across `IMPPPP.ipynb`, `AutoValue_Exp1_Price_Model_Comparison.ipynb`, and `AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb` (CatBoost, XGBoost, LightGBM, Random Forest, Ridge, Linear Regression).
- **Key Deliverables:** Leakage-free benchmark evaluation report comparing MAE, RMSE, R², MAPE, error distributions across vehicle price segments, validation of log-transform inversion (`np.expm1`), and identification of the champion tabular model.
- **Exit Gate:** Formal justification of the most reliable pricing engine based on empirical error distributions rather than raw $R^2$ alone.

### Phase 3: YOLO & CarDD Damage Detection Investigation
- **Objective:** Inspect model provenance, training history, and evaluation metrics for the CarDD YOLO11s checkpoint. Verify strict 6-class CarDD defect schema (`dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`).
- **Key Deliverables:** Benchmarking on real automobile photographs, bounding box coordinate analysis, duplicate candidate detection logic review, and precision/recall audit per defect category.
- **Exit Gate:** Verification of genuine CarDD model weights, strict prohibition of generic COCO 80-class substitutes, and evaluation of multi-view inference capabilities.

### Phase 4: DVM-CAR Dataset Investigation
- **Objective:** Evaluate the feasibility, structure, and potential integration of the DVM-CAR dataset (`Image_table.csv`, `Ad_table.csv`, `Sales_table.csv`, extracted viewpoints).
- **Key Deliverables:** Analysis of image-to-advertisement mappings, multi-view visual consistency, cross-market applicability (UK vs Indian market data), and recommendations for visual reference retrieval vs tabular pricing.
- **Exit Gate:** Defined architectural boundary establishing whether DVM-CAR serves as visual reference retrieval or is excluded from pricing regression.

### Phase 5: Auxiliary Components Audit
- **Objective:** Audit secondary and auxiliary capabilities: Sightengine image authenticity verification, Traceable Repair Reference Catalog schema, duplicate detection algorithms, and Gemini Gen AI explanation assistant.
- **Key Deliverables:** Standalone verification reports for each component assessing reliability, API key safety, and failure isolation.
- **Exit Gate:** Confirmation that external APIs (e.g., Gemini) operate with graceful fallback, guaranteeing 100% uptime for core valuation logic.

### Phase 6: System Integration & Schema Alignment
- **Objective:** Verify technical compatibility across components: input/output tensors, feature schema alignment, image dimensions, missing value handlers, and state management.
- **Key Deliverables:** Integration test harness verifying end-to-end dataflow from raw image upload and specification dictionary to three-tier valuation report.
- **Exit Gate:** Zero type errors, zero schema mismatches, and automated test pass across all interfaces.

### Phase 7: Model Selection & KEEP / IMPROVE / REWORK Decisions
- **Objective:** Formulate definitive classification for every project component: `KEEP`, `IMPROVE`, `REWORK`, `REPLACE`, `DEFER`, or `UNVERIFIED`.
- **Key Deliverables:** `AUTOVALUE_REWORK_RECOMMENDATIONS.md` providing empirical rationale, reused assets, and validation criteria for every subsystem.
- **Exit Gate:** User approval of the architecture recommendations before implementing final code.

### Phase 8: Final Backend Architecture & Verified Demo
- **Objective:** Implement the validated AutoValue v2 backend architecture, test suite, and clean interactive demonstration interface for both local and Colab execution.
- **Key Deliverables:** Production Python backend package, Colab demonstration notebook, unit/integration test suite, and comprehensive capstone documentation.
- **Exit Gate:** Full test suite execution passing HTTP 200, session isolation, and accurate inference verification.

---

## 3. Strict Project Governance Rules

1. **Evidence Preservation:** The canonical research files (`IMPPPP.ipynb`, `AutoValue_Exp1_*.ipynb`, `AutoValue_Exp2_*.ipynb`, model files) must never be overwritten, modified, moved, or deleted.
2. **Phase Isolation:** Work is strictly executed one phase at a time. No phase is initiated without verified completion and approval of the preceding phase.
3. **Zero Price Fabrication:** The system strictly prohibits arbitrary repair deductions or speculative damage depreciation percentages. Repair adjustments require verified, traceable workshop reference catalogs.
4. **Authentic Model Verification:** Generic COCO models or unverified substitute checkpoints must never be passed off as authentic CarDD trained weights.
5. **Security & Redaction:** API keys, secrets, and credentials must never be hardcoded, logged, or exposed in UI components.
