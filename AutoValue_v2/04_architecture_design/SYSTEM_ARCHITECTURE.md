# AutoValue v2 — System Architecture Specification

## 1. Executive Overview & Design Philosophy

**AutoValue v2** is structured as a **modular monolithic Python application** for used-car valuation and physical defect appraisal in the Indian pre-owned automobile market.

Rather than fragmenting the system into independently deployed network microservices with inter-process network overhead, serialization bottlenecks, and distributed state complexities, AutoValue v2 implements a **Single-Process Modular Architecture**. Decoupled Python service classes interact via typed Pydantic v2 interfaces while strictly segregating three distinct functional domains:

1. **Intact Macroeconomic Depreciation (Tier 1):** Market-wide tabular valuation driven by empirical vehicle attributes via a trained CatBoost pipeline.
2. **Computer Vision Defect Perception (Tier 2):** Localized physical surface damage candidate detection via fine-tuned six-class CarDD YOLO11s.
3. **Traceable Mechanical Repair Costing (Tier 3):** Repair costing anchored strictly in verified catalog lookup tables rather than speculative or fabricated percentages.

```
+===================================================================================================+
|                                  AUTOVALLUE V2 ARCHITECTURE INVARIANTS                            |
+===================================================================================================+
|  1. BASE PRICE INVARIANCE: Computer vision detections NEVER directly alter Tier 1 base price.     |
|  2. HUMAN CONFIRMATION GATE: Candidate YOLO detections NEVER alter pricing without human review.  |
|  3. PENDING REVIEW RETENTION: Unreviewed detections remain pending; they are NEVER auto-rejected.  |
|  4. ZERO DETECTIONS != UNDAMAGED: Zero model detections does NOT certify a car as defect-free.    |
|  5. ZERO PRICE FABRICATION: When catalog rates are unverified or missing, status is explicitly    |
|     "Repair estimate unavailable" and adjusted price is None. No arbitrary deductions.           |
|  6. AUXILIARY ISOLATION: Optional auxiliary services (Sightengine, Gemini) failure never blocks.  |
|  7. CRYPTOGRAPHIC PROVENANCE: Models are strictly pinned by SHA-256 signatures.                  |
+===================================================================================================+
```

---

## 2. High-Level Modular Monolithic Architecture

The component architecture and in-process dataflow within the `autovalue` package are illustrated below:

```mermaid
flowchart TD
    subgraph UI_Layer["Presentation Layer (Gradio 4.x UI)"]
        UI_Specs["Vehicle Specs Form (11 Features)"]
        UI_Images["Multi-View Photo Upload (JPEG/PNG)"]
        UI_Review["Human Appraiser Review Canvas"]
        UI_Output["3-Tier Appraisal Report & Executive Summary"]
    end

    subgraph CoreApplication["AutoValue Modular Monolith (autovalue)"]
        AppraisalSvc["AppraisalService (Facade Orchestrator)"]
        GovSvc["GovernanceService (Policy & Invariant Gatekeeper)"]

        subgraph ServiceModules["Decoupled Service Classes"]
            PricingSvc["PricingService (CatBoost Engine)"]
            ImgProcSvc["ImageProcessingService (EXIF & Hashing)"]
            DamageSvc["DamagePerceptionService (YOLO11s CarDD Engine)"]
            HumanSvc["HumanReviewService (Review State Manager)"]
            RepairSvc["RepairEstimationService (Catalog Lookup)"]
            GeminiSvc["GeminiExplanationService (Optional Narrative)"]
            SightengineSvc["SightengineService (Optional Authenticity Filter)"]
        end
    end

    subgraph ArtifactStore["Verified Artifact Storage"]
        Art_CatBoost["catboost_price_model.pkl\nSHA-256: 0191ad31... (2.81 MB)"]
        Art_YOLO["cardd_yolo11s_baseline/best.pt\nSHA-256: dacbca41... (18.28 MB)"]
        Art_Catalog["workshop_repair_catalog.json\nReference Placeholder (Unverified)"]
    end

    %% Ingestion Flow
    UI_Specs -->|"VehicleSpecification"| AppraisalSvc
    UI_Images -->|"Raw Image Bytes / File Paths"| AppraisalSvc

    %% Orchestration Flow
    AppraisalSvc -->|"1. Request Base Price"| PricingSvc
    AppraisalSvc -->|"2. Process Images"| ImgProcSvc
    ImgProcSvc -->|"Cleaned Tensors (640x640)"| DamageSvc
    ImgProcSvc -.->|"Optional Advisory Check"| SightengineSvc

    %% Checkpoint Ingestion
    Art_CatBoost -->|"Loads Checkpoint"| PricingSvc
    Art_YOLO -->|"Loads Weights (CUDA/Colab)"| DamageSvc
    Art_Catalog -->|"Loads Catalog"| RepairSvc

    %% Tier 1 Valuation
    PricingSvc -->|"Tier 1: BasePricePrediction"| GovSvc
    GovSvc -->|"Validated Base Price"| AppraisalSvc

    %% Tier 2 Perception & Human Review
    DamageSvc -->|"Candidate DamageDetections"| AppraisalSvc
    AppraisalSvc -->|"Unreviewed Candidates (PENDING)"| UI_Review
    UI_Review -->|"Appraiser Decisions (Confirm/Reject/Modify)"| HumanSvc
    HumanSvc -->|"Audited ConfirmedDefects"| GovSvc
    GovSvc -->|"Verified Defect Set"| AppraisalSvc

    %% Tier 3 Repair Costing
    AppraisalSvc -->|"Confirmed Defects & Segment"| RepairSvc
    RepairSvc -->|"Tier 3: RepairEstimate"| GovSvc
    GovSvc -->|"Audited Repair Range"| AppraisalSvc

    %% Narrative Generation (Optional)
    AppraisalSvc -->|"Structured Fact Summary"| GeminiSvc
    GeminiSvc -.->|"Executive Narrative (Optional)"| AppraisalSvc

    %% Final Output
    AppraisalSvc -->|"FinalAppraisalReport"| UI_Output
```

---

## 3. The 3-Tier Valuation Governance Framework

```
+====================================================================================================+
|                                  3-TIER VALUATION STRUCTURE                                       |
+====================================================================================================+
|  TIER 1: UNDAMAGED BASE MARKET VALUE                                                               |
|  -----------------------------------                                                               |
|  - Engine: CatBoost Regressor Pipeline trained on 15,402 CarDekho records.                         |
|  - Inputs: 11 vehicle specifications. Primary specs required; optional secondary technical specs   |
|            default to pipeline median imputation.                                                  |
|  - Target Inversion: Inverted from log1p scale via np.expm1().                                     |
|  - Output: Baseline Market Price (INR).                                                            |
|  - Confidence Intervals: Marked PENDING_EMPIRICAL_CALIBRATION (reported RMSE is INR ₹ 164,129.73).|
|  - Invariant: Completely independent of image upload or defect detection.                          |
+----------------------------------------------------------------------------------------------------+
|  TIER 2: COMPUTER VISION PERCEPTION LOG & HUMAN APPRAISER REVIEW GATE                              |
|  --------------------------------------------------------------------                              |
|  - Engine: Ultralytics YOLO11s trained on 4,000 CarDD vehicle defect images (6 classes).           |
|  - Output: Candidate bounding box hypotheses with confidence >= 0.25.                              |
|  - Zero Detections Caveat: Zero detections does NOT certify a vehicle as undamaged.                |
|  - Review Gate: All candidate detections remain in PENDING_REVIEW until explicitly acted upon      |
|    by the human appraiser. Unreviewed detections are NEVER automatically rejected.                 |
|  - Invariant: Zero monetary deductions occur in Tier 2.                                            |
+----------------------------------------------------------------------------------------------------+
|  TIER 3: INDICATIVE REPAIR-ADJUSTED VALUATION RANGE                                               |
|  --------------------------------------------------                                                |
|  - Engine: Workshop Repair Reference Catalog.                                                      |
|  - Provenance Status: Catalog contains unverified placeholder estimates (15 of 18 combinations).   |
|  - Deduction: Adjusted Min = Base Price - Max Repair; Adjusted Max = Base Price - Min Repair.      |
|  - Zero-Fabrication Mandate: If a confirmed defect has no verified catalog rate, status is strictly|
|    "Repair estimate unavailable", repair cost is None, and adjusted price range is None.           |
+====================================================================================================+
```

---

## 4. Modular Monolith Service Architecture

Instead of distributed microservices, AutoValue v2 organizes functionality into 8 cohesive service classes residing in the `autovalue` Python package:

| Service Class | Role in Modular Monolith | Primary Input | Primary Output | Failure Mode Fallback |
| :--- | :--- | :--- | :--- | :--- |
| **`PricingService`** | Intact base price regression via CatBoost | `VehicleSpecification` | `BasePricePrediction` | Fails fast on invalid schema; pipeline median imputation for `np.nan` |
| **`DamagePerceptionService`** | Multi-view defect detection via CarDD YOLO11s | `list[UploadedImage]` | `list[DamageDetection]` | Marked `PERCEPTION_UNAVAILABLE`; enables manual defect logging |
| **`ImageProcessingService`** | Image ingestion, EXIF correction, hashing | `Raw Bytes / Paths` | `UploadedImage` | Rejects corrupt images; flags duplicate hashes |
| **`HumanReviewService`** | Appraiser review session state manager | `list[HumanReviewDecision]` | `list[ConfirmedDefect]` | Unreviewed detections remain `PENDING_REVIEW`; zero auto-rejection |
| **`RepairEstimationService`** | Workshop catalog lookup & cost aggregation | `list[ConfirmedDefect]` | `RepairEstimate` | Zero-fabrication fallback: returns `Repair estimate unavailable` |
| **`GovernanceService`** | Cross-tier invariant validation & audit logging | Multi-Tier Artifacts | `GovernanceAuditLog` | Blocks report generation if invariant violation detected |
| **`AppraisalService`** | Facade orchestrating in-process appraisal workflow | `AppraisalRequest` | `FinalAppraisalReport` | Generates valid partial reports (e.g. Tier 1 only if no images) |
| **`GeminiExplanationService`** | Optional multimodal natural language narrative | `FinalAppraisalReport` | `Optional[str]` (Markdown) | Rule-based template fallback on missing key, timeout, or error |

---

## 5. Runtime & Dual-Environment Deployment Model

```
+---------------------------------------------------------------------------------------------------+
|                                     DUAL-RUNTIME ARCHITECTURE                                     |
+---------------------------------------------------------------------------------------------------+
|                                                                                                   |
|  PROFILE A: Google Colab Unified GPU Runtime (Demonstration & Verification)                       |
|  --------------------------------------------------------------------------                       |
|  - Hardware: Nvidia Tesla T4 GPU (16 GB VRAM) + Intel Xeon CPU.                                   |
|  - Execution: In-process modular monolith. YOLO11s runs on CUDA (< 25 ms/img). CatBoost on CPU.    |
|  - Storage: Google Drive mounted at /content/drive/ for authentic checkpoints.                    |
|  - Presentation: Gradio 4.x running directly inside Colab (inline or shareable public link).      |
|                                                                                                   |
|  PROFILE B: Local CPU Standalone Runtime (Development & Offline Testing)                          |
|  -----------------------------------------------------------------------                          |
|  - Hardware: Local x86_64 CPU (Zero GPU requirement).                                             |
|  - Execution: In-process modular monolith. PricingService runs live CatBoost (10.26 ms).          |
|    DamagePerceptionService runs with simulated/mocked CarDD detections.                           |
|  - Presentation: Gradio 4.x on localhost:7860.                                                    |
|                                                                                                   |
+---------------------------------------------------------------------------------------------------+
```

---

## 6. Cryptographic Provenance & Outstanding Prerequisites

```
+---------------------------------------------------------------------------------------------------+
|                                  ARTIFACT CRYPTOGRAPHIC REGISTRY                                  |
+---------------------------------------------------------------------------------------------------+
|  1. CATBOOST PRICING CHECKPOINT:                                                                  |
|     File: models/catboost_price_model.pkl                                                         |
|     Size: 2,945,849 bytes (2.81 MB)                                                               |
|     SHA-256: 0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f                   |
|     Status: LOCALLY VERIFIED (Holdout MAE ₹ 88,527.22; RMSE ₹ 164,129.73 in INR space)            |
|                                                                                                   |
|  2. CARDD YOLO11S DAMAGE DETECTION CHECKPOINT:                                                    |
|     File: /content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/...     |
|     Size: 19,168,087 bytes (18.28 MB)                                                             |
|     SHA-256: dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca                   |
|     Status: AUTHENTIC REMOTE ARTIFACT (Requires Colab GPU Fresh Verification Prerequisite)        |
|                                                                                                   |
|  3. REJECTED LOCAL COCO PLACEHOLDER:                                                              |
|     File: models/best.pt                                                                          |
|     Size: 19,313,293 bytes (18.42 MB)                                                             |
|     SHA-256: 85a76fe8aeaaec0f9dfc29fcfda74fa87640828551da74d3d2db73b64bc95f3a                   |
|     Status: PERMANENTLY REJECTED (80-class COCO generic weights, NOT CarDD)                       |
|                                                                                                   |
|  4. WORKSHOP REPAIR REFERENCE CATALOG:                                                            |
|     File: AutoValue_v2/04_architecture_design/workshop_repair_catalog.json                        |
|     Status: UNVERIFIED REFERENCE PLACEHOLDER (15 of 18 combinations; zero-fabrication active)     |
+---------------------------------------------------------------------------------------------------+
```
