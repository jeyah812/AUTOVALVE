# AutoValue v2 — Phase 4.1 Architecture Correction Report

**Phase:** Phase 4.1 (Architecture Corrections & Specification Hardening)  
**Date:** 2026-11-26  
**Status:** **CORRECTION PASS COMPLETE** — Awaiting Gate 4 Approval  
**Working Directory:** `c:\Users\Harshini Darshan\OneDrive\Desktop\auto`  
**Target Specifications Directory:** `AutoValue_v2\04_architecture_design`  

---

## 1. Identified Issues & Empirical Audit Findings

During the architectural audit of Phase 4 deliverables, five primary areas of inconsistency, ungrounded claims, and operational ambiguities were identified:

### Issue 1.1: Repair Catalog Provenance & Unsubstantiated Empirical Claims
- **Audit Finding:** The reference catalog `workshop_repair_catalog.json` contained claims that rates were "empirically verified" and derived from an "audited Indian multi-brand workshop schedule". An audit of the research history in `IMPPPP.ipynb`, experiment notebooks, and workspace files revealed that no empirical workshop survey dataset or rate card file exists in the repository.
- **Defect Matrix Audit:** For the 6 authentic CarDD classes (`dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`) across 3 severity levels (`minor`, `moderate`, `severe`), there are $6 \times 3 = 18$ potential combinations. The existing catalog contained only 15 entries. The following 3 combinations were completely unpopulated:
  1. `glass_shatter` : `minor`
  2. `glass_shatter` : `moderate`
  3. `tire_flat` : `moderate`

### Issue 1.2: Pydantic Input Schema Contradiction & Column Ordering
- **Audit Finding:** In `PYDANTIC_SCHEMAS.md`, `VehicleSpecification` declared `mileage` and `engine` as strictly required fields (`...`), while `SERVICE_INTERFACE_SPEC.md` and `TEST_STRATEGY.md` claimed that missing numerical specifications would fall back to median imputation. Any payload omitting `mileage` would fail Pydantic validation before reaching `PricingService`.
- **Feature Name and Order Mismatch:** The feature list in the schema was ordered `['vehicle_age', 'km_driven', 'mileage', ...]`, whereas the trained pipeline artifact (`models/catboost_price_model.pkl`) specifically registered `feature_names_in_`:
  `['brand', 'model', 'vehicle_age', 'km_driven', 'seller_type', 'fuel_type', 'transmission_type', 'mileage', 'engine', 'max_power', 'seats']`.
- **Pipeline Introspection:** Inspecting `models/catboost_price_model.pkl` revealed that its `ColumnTransformer` already contains `SimpleImputer(strategy='median')` on all 6 numeric columns: `['vehicle_age', 'km_driven', 'mileage', 'engine', 'max_power', 'seats']`.

### Issue 1.3: Confidence Interval Metric Conflation (INR vs Log Space)
- **Audit Finding:** `SERVICE_INTERFACE_SPEC.md` and `SYSTEM_ARCHITECTURE.md` specified calculating statistical 90% confidence intervals using an additive log-scale formula ($\pm 1.645 \times RMSE$). Inspection of `AutoValue_Exp1_Price_Model_Comparison.ipynb` (Cell 1348) demonstrated that the reported holdout RMSE ($₹ 164,129.73$) was calculated in **INR space** on `y_test_actual` vs `np.expm1(y_pred_log)`.
- **Mathematical Invalidity:** Applying an INR RMSE ($164,129$) to a log prediction ($\sim 12.0 - 14.0$) would produce nonsensical results. Furthermore, the original research notebooks never developed, calibrated, or validated a confidence interval formula.

### Issue 1.4: YOLO Perception & Human Review State Ambiguities
- **Audit Finding 1 (Conflating Zero Detections with Undamaged Status):** Phase 4 architecture stated that if YOLO returned zero detections, the vehicle was classified as clean/undamaged with $P_{\text{adjusted}} = P_{\text{base}}$. Computer vision false negatives or unphotographed vehicle sides mean zero detections is not proof of an undamaged vehicle.
- **Audit Finding 2 (Auto-Rejection of Unreviewed Detections):** The review service specification stated that unreviewed candidate detections defaulted to `REJECT`. This risked silently ignoring severe physical defects that an appraiser failed to review.
- **Audit Finding 3 (Cross-View Deduplication Flaw):** `DamagePerceptionService` claimed to deduplicate candidate detections across camera views using 2D bounding box coordinates $[x_1, y_1, x_2, y_2]$. 2D pixel coordinates across disparate viewpoints (e.g. front vs side-left) have completely different coordinate frames and cannot be deduplicated without 3D camera geometry.

### Issue 1.5: Over-Engineered Microservices Deployment Model
- **Audit Finding:** Phase 4 framed the system as "8 independently deployed microservices", introducing unnecessary distributed systems baggage (RPC/HTTP serialization, multi-process orchestration, service discovery) for an application that runs within a single Colab runtime or local process.

---

## 2. Corrections Executed

The following corrections were implemented across the Phase 4 specification files:

| # | Component / File | Correction Executed |
| :---: | :--- | :--- |
| **1** | **`workshop_repair_catalog.json`** | - Removed claims of empirical verification; marked catalog as `UNVERIFIED_PENDING_EMPIRICAL_AUDIT`.<br>- Documented audit results: 15 populated entries out of 18 combinations; identified the 3 missing combinations.<br>- Strictly refrained from inventing replacement rates for missing combinations.<br>- Enforced zero-fabrication fallback rule. |
| **2** | **`PYDANTIC_SCHEMAS.md`** | - Aligned `CATBOOST_PIPELINE_FEATURE_ORDER` with the trained pipeline's exact `feature_names_in_`.<br>- Resolved input consistency: mandatory fields (`brand`, `model`, `vehicle_age`, `km_driven`, `seller_type`, `fuel_type`, `transmission_type`) remain required; secondary technical specs (`mileage`, `engine`, `max_power`, `seats`) are typed as `Optional[float] = None`.<br>- `to_catboost_df()` passes `np.nan` for `None`, natively activating the pipeline's internal `SimpleImputer(strategy='median')`.<br>- Marked confidence bounds as `lower_bound_inr: None`, `upper_bound_inr: None`, and `confidence_interval_status: "PENDING_EMPIRICAL_CALIBRATION"`.<br>- Added `DamagePerceptionStatusEnum` and `HumanReviewStatusEnum`. Unreviewed candidates initialize as `PENDING_REVIEW`.<br>- Removed cross-view 2D bounding box deduplication. |
| **3** | **`SYSTEM_ARCHITECTURE.md`** | - Replaced the 8 microservices concept with a **Modular Monolithic Python Application** (`autovalue`) operating in a single process.<br>- Preserved decoupled service classes and typed interfaces.<br>- Documented dual-runtime deployment: CatBoost on CPU and YOLO11s on Google Colab GPU (Tesla T4) with Gradio 4.x UI.<br>- Updated Tier 1 description regarding INR RMSE and pending confidence interval calibration.<br>- Updated Tier 2 description: zero detections $\ne$ undamaged vehicle; unreviewed detections remain pending. |
| **4** | **`SERVICE_INTERFACE_SPEC.md`** | - Redefined service interfaces as Python class methods within the `autovalue` package.<br>- Preserved exact 11 CatBoost features and column ordering in `PricingService`.<br>- Formalized missing numerical handling via pipeline `SimpleImputer`.<br>- Enforced that `HumanReviewService` keeps unreviewed detections in `PENDING_REVIEW` with zero auto-rejection.<br>- Formalized catalog status in `RepairEstimationService` and zero-fabrication fallback. |
| **5** | **`APPRAISAL_GOVERNANCE.md`** | - Updated Five Core Governance Laws: Law 2 (Human Confirmation & Pending Retention), Law 3 (Zero Fabrication), Law 4 (Distinct Perception States).<br>- Defined 6 distinct perception/review states, explicitly stating that `ZERO_DETECTIONS_LOGGED` does not equal undamaged vehicle.<br>- Updated review state machine (`stateDiagram-v2`) ensuring all candidates must be audited before finalizing review.<br>- Reaffirmed that Gemini and Sightengine are optional auxiliary components. |
| **6** | **`TEST_STRATEGY.md`** | - Re-architected test pyramid for an in-process modular monolith.<br>- Corrected Scenario 2 to test optional specs (`mileage=None`, `engine=None`) with median imputation.<br>- Corrected Scenario 6 to distinguish zero detections from appraiser undamaged confirmation.<br>- Corrected Scenario 7 to verify that unreviewed detections do not auto-reject.<br>- Corrected Scenario 10 to test unpopulated catalog combination (`glass_shatter:minor`) triggering zero-fabrication fallback.<br>- Added unit test asserting `confidence_interval_status == "PENDING_EMPIRICAL_CALIBRATION"`. |
| **7** | **`PHASE_4_SUMMARY.md`** | - Re-synthesized Phase 4 and 4.1 deliverables and compliance matrix.<br>- Documented all 5 correction areas and Gate 4 checklist. |

---

## 3. Unresolved Items & Pending Future Work

The following items are recognized as unresolved and pending future empirical research or deployment phases:

1. **Empirical Workshop Repair Rate Sourcing:**
   - The reference catalog currently contains 15 unverified placeholder entries and 3 missing combinations.
   - Sourcing an authoritative, empirically audited rate schedule from authorized Indian service networks or insurance claims schedules remains an open operational task.
   - **Governance Safeguard:** In the interim, the Zero-Fabrication Mandate strictly prevents arbitrary estimations.
2. **Statistically Calibrated Confidence Intervals:**
   - Because the reported RMSE ($₹ 164,129.73$) is in INR space and heteroscedasticity was noted across price segments, a calibrated prediction interval (e.g. via Conformal Prediction or quantile regression) must be researched before emitting lower/upper price bounds.
   - **Governance Safeguard:** Confidence intervals are explicitly marked `PENDING_EMPIRICAL_CALIBRATION`, and no unsupported formula is implemented.
3. **Multi-View 3D Spatial Defect Deduplication:**
   - Deduplicating the same physical defect visible across multiple camera angles requires 3D camera pose estimation, feature-point matching, or bounding box re-identification networks.
   - **Governance Safeguard:** For the MVP, defects are logged per viewpoint, and the human appraiser is relied upon to merge duplicate detections during the review gate.

---

## 4. Evidence That Was Unavailable

1. **Empirical Workshop Labor & Parts Survey Data:** No historical CSV or database of Indian workshop repair rates exists in the accessible workspace or original notebooks.
2. **Log-Space Validation Error Distributions:** While holdout $R^2$ ($0.9527$), MAE ($₹ 88,527.22$), and RMSE ($₹ 164,129.73$) were computed in INR space, fold-level log-scale error variances for conformal intervals were not preserved.
3. **Live Colab GPU Hardware:** The local workstation operates in CPU mode. Live verification of the 18.28 MB CarDD YOLO11s checkpoint remains an unexecuted integration prerequisite pending Google Colab GPU execution.

---

## 5. Strict Governance Confirmation

- [x] **Zero backend code implemented.** All deliverables are technical specifications and schema definitions.
- [x] **Zero trained models or checkpoints modified.** `models/catboost_price_model.pkl` (SHA-256 `0191ad31...`) remains completely untouched.
- [x] **Zero datasets or notebooks modified.** `IMPPPP.ipynb`, `AutoValue_Demo.ipynb`, `cardekho_dataset.csv`, etc., remain strictly preserved.
- [x] **Zero retraining executed.** CatBoost and YOLO11 were not retrained.
- [x] **Zero repair rates invented.** Unpopulated combinations remain unpopulated; existing rates are flagged unverified.
- [x] **Phase 5 NOT initiated.** Work is halted at Gate 4 awaiting user approval.
