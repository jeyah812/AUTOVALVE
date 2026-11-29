# AutoValue v2 — Service Interface Specifications

This document defines the technical and behavioral contracts for the 8 modular service classes comprising the AutoValue v2 modular monolithic Python application (`autovalue`). Every service executes in-process within a unified Python runtime, adhering strictly to typed Pydantic v2 schemas and deterministic error handling.

---

## 1. `PricingService`

### 1.1 Responsibilities
- Ingest validated vehicle specifications (`VehicleSpecification`).
- Construct the exact 11-feature dataframe required by the pre-trained CatBoost pipeline.
- Preserve the exact feature names and column order: `['brand', 'model', 'vehicle_age', 'km_driven', 'seller_type', 'fuel_type', 'transmission_type', 'mileage', 'engine', 'max_power', 'seats']`.
- Pass `np.nan` for omitted secondary technical specifications (`mileage`, `engine`, `max_power`, `seats`), allowing the pipeline's internal `SimpleImputer(strategy='median')` to apply training medians natively.
- Execute fast tabular inference on CPU (benchmark latency: $10.26$ ms).
- Invert the log-transformed prediction using `np.expm1()`.
- Return an immutable `BasePricePrediction` payload.

### 1.2 Confidence Interval Methodology Note
The reported holdout RMSE ($₹ 164,129.73$) was calculated in **INR space**, not log space. Using INR RMSE directly in an additive log interval ($\pm 1.645 \times RMSE$) is mathematically invalid. Because no calibrated confidence interval formula was established in the original research, confidence bounds are marked `lower_bound_inr: None`, `upper_bound_inr: None`, and `confidence_interval_status: "PENDING_EMPIRICAL_CALIBRATION"`.

### 1.3 Typed Inputs and Outputs
```python
class PricingService:
    def predict_base_price(self, spec: VehicleSpecification) -> BasePricePrediction:
        ...
```
- **Input:** `spec: VehicleSpecification`
- **Output:** `BasePricePrediction`

### 1.4 Dependencies & Required Artifacts
- **Python Libraries:** `catboost`, `pandas`, `numpy`, `joblib`, `pydantic`.
- **Artifact:** `models/catboost_price_model.pkl` (SHA-256: `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`, 2.81 MB).

---

## 2. `DamagePerceptionService`

### 2.1 Responsibilities
- Ingest preprocessed car images (`UploadedImage`).
- Run batched or single-frame object detection using the fine-tuned CarDD YOLO11s checkpoint.
- Filter candidate detections by confidence threshold ($\tau \ge 0.25$).
- Map class IDs to the strict CarDD 6-class schema: `dent`, `scratch`, `crack`, `glass_shatter`, `lamp_broken`, `tire_flat`.
- Extract normalized bounding box coordinates $[x_{\min}, y_{\min}, x_{\max}, y_{\max}] \in [0.0, 1.0]$.
- Assign initial status `review_status = PENDING_REVIEW` to every detected candidate.
- Return structured `list[DamageDetection]`.

### 2.2 Operational Clarifications
- **Zero Detections $\ne$ Undamaged Vehicle:** If YOLO returns zero bounding boxes above threshold, it sets status `ZERO_DETECTIONS_LOGGED`. This does NOT certify the vehicle as undamaged; appraiser confirmation is required.
- **No 2D Bounding Box Deduplication Across Views:** 2D bounding boxes across different camera angles cannot be deduplicated using 2D coordinates alone. Candidates from each viewpoint are logged distinctly.

### 2.3 Typed Inputs and Outputs
```python
class DamagePerceptionService:
    def detect_defects(self, images: list[UploadedImage], conf_threshold: float = 0.25) -> list[DamageDetection]:
        ...
```
- **Input:** `images: list[UploadedImage]`, `conf_threshold: float = 0.25`
- **Output:** `list[DamageDetection]`

### 2.4 Dependencies & Required Artifacts
- **Python Libraries:** `ultralytics`, `torch`, `torchvision`, `pillow`, `numpy`.
- **Artifact:** `/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt` (SHA-256: `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`, 18.28 MB).

---

## 3. `ImageProcessingService`

### 3.1 Responsibilities
- Ingest raw image files (bytes or paths) uploaded by user or appraiser.
- Validate MIME type (`image/jpeg`, `image/png`, `image/webp`), file size ($\le 15 \text{ MB}$), and decodability.
- Automatically correct EXIF orientation.
- Compute SHA-256 fingerprint and perceptual hash (dHash).
- Standardize image dimensions to $640 \times 640$ (letterboxed with aspect ratio preservation).
- Optionally dispatch non-blocking advisory check to Sightengine.
- Return structured `UploadedImage` instances.

### 3.2 Typed Inputs and Outputs
```python
class ImageProcessingService:
    def process_upload(self, file_bytes: bytes, file_name: str, viewpoint: str = "unspecified") -> UploadedImage:
        ...
```
- **Input:** `file_bytes: bytes`, `file_name: str`, `viewpoint: str`
- **Output:** `UploadedImage`

---

## 4. `HumanReviewService`

### 4.1 Responsibilities
- Manage the human appraiser review lifecycle for candidate detections.
- Present candidate `DamageDetection` items to the appraiser.
- Record explicit appraiser actions: `CONFIRM`, `REJECT`, or `MODIFY` (adjust severity or class).
- Allow manual defect entry for uncaptured physical damage.
- Output audited `list[ConfirmedDefect]` for downstream Tier 3 repair costing.

### 4.2 Review Invariants
- **Unreviewed Detections Remain Pending:** Unreviewed detections remain in `PENDING_REVIEW`. They are **never automatically rejected**.
- **Human Confirmation Precondition:** Tier 3 repair estimation cannot be executed until the appraiser explicitly audits all candidate detections or completes the review session.

### 4.3 Typed Inputs and Outputs
```python
class HumanReviewService:
    def submit_review_decisions(
        self,
        session_id: str,
        decisions: list[HumanReviewDecision],
        manual_defects: list[ConfirmedDefect] = []
    ) -> list[ConfirmedDefect]:
        ...
```
- **Input:** `session_id: str`, `decisions: list[HumanReviewDecision]`, `manual_defects: list[ConfirmedDefect]`
- **Output:** `list[ConfirmedDefect]`

---

## 5. `RepairEstimationService`

### 5.1 Responsibilities
- Ingest verified `list[ConfirmedDefect]`.
- Query `workshop_repair_catalog.json` for itemized labor and parts rates.
- Aggregate min and max repair cost intervals in INR.
- Strictly enforce the **Zero-Fabrication Mandate**.

### 5.2 Catalog Provenance & Zero-Fabrication Mandate
- **Catalog Status:** The catalog currently contains 15 populated entries out of 18 possible damage-class/severity combinations ($6 \times 3$). Three combinations (`glass_shatter:minor`, `glass_shatter:moderate`, `tire_flat:moderate`) are unpopulated. Existing rates are unverified reference placeholders.
- **Zero-Fabrication Enforcement:** If any confirmed defect corresponds to an unpopulated, unverified, or unmapped entry, the service strictly returns:
  * `status = "Repair estimate unavailable"`
  * `total_repair_min = None`, `total_repair_max = None`
  * Indicative adjusted price range is set to `None`.
  * Arbitrary percentage-based deductions are strictly prohibited.

### 5.3 Typed Inputs and Outputs
```python
class RepairEstimationService:
    def calculate_repair_estimate(
        self,
        defects: list[ConfirmedDefect],
        vehicle_segment: str = "Mid-Range"
    ) -> RepairEstimate:
        ...
```
- **Input:** `defects: list[ConfirmedDefect]`, `vehicle_segment: str`
- **Output:** `RepairEstimate`

---

## 6. `GovernanceService`

### 6.1 Responsibilities
- Serve as the in-process policy and cryptographic gatekeeper.
- Verify checkpoint SHA-256 signatures upon startup.
- Validate state transitions across Tier 1, Tier 2, and Tier 3.
- Verify that Tier 1 Base Price is never altered by unconfirmed perception detections.
- Verify that if `RepairEstimate.status == "Repair estimate unavailable"`, `min_adjusted_price` is strictly `None`.
- Emit an immutable `GovernanceAuditLog` attached to every appraisal report.

### 6.2 Typed Inputs and Outputs
```python
class GovernanceService:
    def audit_appraisal(
        self,
        base_price: BasePricePrediction,
        detections: list[DamageDetection],
        confirmed_defects: list[ConfirmedDefect],
        repair_estimate: RepairEstimate
    ) -> GovernanceAuditLog:
        ...
```

---

## 7. `AppraisalService`

### 7.1 Responsibilities
- Act as the central orchestrator (Facade pattern) coordinating in-process workflow across all service classes.
- Sequence appraisal execution: Specification $\rightarrow$ Tier 1 $\rightarrow$ Image Upload $\rightarrow$ Tier 2 $\rightarrow$ Human Review $\rightarrow$ Tier 3 $\rightarrow$ Governance Audit $\rightarrow$ Optional Narrative $\rightarrow$ Final Assembly.
- Assemble the unified `FinalAppraisalReport`.

### 7.2 Typed Inputs and Outputs
```python
class AppraisalService:
    def execute_appraisal(self, request: AppraisalRequest) -> FinalAppraisalReport:
        ...
```

---

## 8. `GeminiExplanationService` (Optional Auxiliary)

### 8.1 Responsibilities
- Assemble verified factual figures from Tier 1, Tier 2, and Tier 3 into a structured prompt.
- Query Gemini Flash via the official `google-genai` SDK using `GEMINI_API_KEY`.
- Enforce strict anti-hallucination rules: never recalculate prices, never invent defects, never contradict numbers.
- If API key is missing or quota is exhausted, generate a deterministic, auditable markdown template.
- Core appraisal functionality is 100% operational with or without Gemini.

### 8.2 Typed Inputs and Outputs
```python
class GeminiExplanationService:
    def generate_narrative(self, appraisal_data: FinalAppraisalReport) -> Optional[str]:
        ...
```
