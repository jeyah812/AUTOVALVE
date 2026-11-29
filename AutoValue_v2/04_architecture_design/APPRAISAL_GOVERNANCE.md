# AutoValue v2 — Appraisal Governance & Integrity Specification

## 1. Governance Principles & Ethical Foundation

AutoValue v2 enforces strict scientific, operational, and ethical governance within a unified modular monolithic Python architecture:

```
+====================================================================================================+
|                                    FIVE CORE GOVERNANCE LAWS                                       |
+====================================================================================================+
|  LAW 1: SEPARATION OF CONCERNS                                                                     |
|  Intact market depreciation (Tier 1) and physical defect appraisal (Tier 2/3) must remain          |
|  strictly separated. Computer vision detections never directly alter Tier 1 base price.            |
+----------------------------------------------------------------------------------------------------+
|  LAW 2: HUMAN-IN-THE-LOOP SUPREMACY & PENDING RETENTION                                            |
|  Computer vision detections are candidate hypotheses. No detection may alter pricing without      |
|  human appraiser confirmation. Unreviewed detections remain in PENDING_REVIEW; they are NEVER       |
|  automatically rejected or dismissed.                                                             |
+----------------------------------------------------------------------------------------------------+
|  LAW 3: THE ZERO-FABRICATION MANDATE                                                               |
|  Every single rupee of repair deduction must map directly to an auditable line item in a verified  |
|  repair catalog. If a rate is unverified, missing, or unmapped, the system strictly outputs        |
|  "Repair estimate unavailable" and leaves adjusted price as None. Never invent numbers.           |
+----------------------------------------------------------------------------------------------------+
|  LAW 4: DISTINCT ASSESSMENT & PERCEPTION STATES                                                    |
|  "No images uploaded", "Perception unavailable", "Zero detections logged", "Defects awaiting       |
|  review", and "Confirmed undamaged by appraiser" are distinct states. Zero detections by YOLO      |
|  does NOT equal proof of an undamaged vehicle.                                                     |
+----------------------------------------------------------------------------------------------------+
|  LAW 5: AUXILIARY SERVICE ISOLATION                                                                |
|  Generative AI and image forensics are purely optional layers. Their availability, quota, or       |
|  latency must never impede, alter, or halt core appraisal execution.                              |
+====================================================================================================+
```

---

## 2. Distinct Perception & Review States

To prevent operational ambiguity, AutoValue v2 defines six distinct states:

```
+================================+====================================================================+
| Perception / Review State      | Operational Definition & Downstream Handling                       |
+================================+====================================================================+
| 1. NO_IMAGES_PROVIDED          | User requested appraisal using specifications only. Tier 1 base    |
|                                | price is fully calculated. Tier 2 and Tier 3 are marked SKIPPED.   |
+--------------------------------+--------------------------------------------------------------------+
| 2. PERCEPTION_UNAVAILABLE      | YOLO model could not run (missing weights or GPU error) or image   |
|                                | processing failed. Appraiser may input defects manually.           |
+--------------------------------+--------------------------------------------------------------------+
| 3. ZERO_DETECTIONS_LOGGED      | YOLO ran successfully; no candidate bounding boxes exceeded conf   |
|                                | >= 0.25. DOES NOT CERTIFY VEHICLE AS UNDAMAGED. Appraiser must     |
|                                | visually inspect photographs and confirm undamaged status.         |
+--------------------------------+--------------------------------------------------------------------+
| 4. DEFECTS_AWAITING_REVIEW     | YOLO returned >= 1 candidate detections. Candidates remain in      |
|                                | PENDING_REVIEW state. NO PRICE DEDUCTIONS CAN OCCUR IN THIS STATE. |
|                                | System strictly prohibits auto-rejecting unreviewed candidates.    |
+--------------------------------+--------------------------------------------------------------------+
| 5. DEFECTS_CONFIRMED           | Appraiser explicitly reviewed candidates and confirmed >= 1 defect |
|                                | (or logged manual defects). Proceeds to Tier 3 repair costing.     |
+--------------------------------+--------------------------------------------------------------------+
| 6. ALL_DEFECTS_REJECTED        | Appraiser audited all candidates and explicitly marked each as     |
|                                | REJECTED (with audit reason, e.g. reflection). Vehicle treated as  |
|                                | undamaged; Adjusted Price = Base Price.                            |
+================================+====================================================================+
```

---

## 3. The Zero-Fabrication Mandate: Mathematical Definition

### 3.1 Formal Valuation Logic
Let $P_{\text{base}}$ be the intact Tier 1 base price in INR returned by the CatBoost model.  
Let $\mathcal{D} = \{d_1, d_2, \dots, d_k\}$ be the set of confirmed physical defects.  
Let $\mathcal{C}$ be the verified workshop repair reference catalog.

For each defect $d_i \in \mathcal{D}$, let $c(d_i) = [\text{cost}_{\min}(d_i), \text{cost}_{\max}(d_i)]$ be the catalog repair cost interval.

$$\text{If } \mathcal{D} = \emptyset \text{ (Confirmed Undamaged by Appraiser):}$$
$$\text{Status} = \text{"No defects confirmed"}$$
$$R_{\min} = 0, \quad R_{\max} = 0$$
$$P_{\text{adjusted, min}} = P_{\text{base}}, \quad P_{\text{adjusted, max}} = P_{\text{base}}$$

$$\text{If } \mathcal{D} \ne \emptyset \text{ and } \forall d_i \in \mathcal{D}, c(d_i) \text{ is verified in } \mathcal{C}:$$
$$\text{Status} = \text{"Calculated"}$$
$$R_{\min} = \sum_{i=1}^k \text{cost}_{\min}(d_i), \quad R_{\max} = \sum_{i=1}^k \text{cost}_{\max}(d_i)$$
$$P_{\text{adjusted, min}} = \max\left(0, P_{\text{base}} - R_{\max}\right)$$
$$P_{\text{adjusted, max}} = \max\left(0, P_{\text{base}} - R_{\min}\right)$$

$$\text{If } \exists d_j \in \mathcal{D} \text{ such that } c(d_j) \text{ is unverified or missing from } \mathcal{C}:$$
$$\text{Status} = \text{"Repair estimate unavailable"}$$
$$R_{\min} = \text{None}, \quad R_{\max} = \text{None}$$
$$P_{\text{adjusted, min}} = \text{None}, \quad P_{\text{adjusted, max}} = \text{None}$$

> [!IMPORTANT]
> The catalog currently contains unverified placeholder estimates (15 populated of 18 combinations). In accordance with the Zero-Fabrication Mandate, unverified or unpopulated rates must not be presented as empirical ground truth, and missing rates must never be fabricated.

---

## 4. Human-in-the-Loop Review State Machine

```mermaid
stateDiagram-v2
    [*] --> IngestImages: User Uploads Images
    IngestImages --> RunYOLO: Image Validation Passed
    IngestImages --> PerceptionUnavailable: File Corrupted / Format Error

    RunYOLO --> ZeroDetectionsLogged: No BBoxes >= 0.25 Conf
    RunYOLO --> CandidatesFound: >= 1 BBox >= 0.25 Conf
    RunYOLO --> PerceptionUnavailable: Inference Failure / Model Missing

    ZeroDetectionsLogged --> AppraiserVisualInspection: Appraiser Inspects Views
    AppraiserVisualInspection --> DefectsConfirmed: Manual Defects Added
    AppraiserVisualInspection --> ConfirmedUndamaged: Appraiser Confirms Clean

    CandidatesFound --> PendingReviewQueue: All Candidates in PENDING_REVIEW
    PendingReviewQueue --> CandidateAudited: Appraiser Explicitly Acts on Box

    state CandidateAudited {
        [*] --> ActionSelected
        ActionSelected --> Confirmed: Action = CONFIRM (Specify Severity)
        ActionSelected --> Rejected: Action = REJECT (Audit Reason Required)
        ActionSelected --> Modified: Action = MODIFY (Adjust Class/Severity)
    }

    CandidateAudited --> CheckReviewComplete: Are All Candidates Audited?
    CheckReviewComplete --> PendingReviewQueue: Candidates Still Pending
    CheckReviewComplete --> EvaluateConfirmedSet: All Candidates Audited

    EvaluateConfirmedSet --> ConfirmedUndamaged: All Candidates Rejected & No Manual Defects
    EvaluateConfirmedSet --> DefectsConfirmed: >= 1 Confirmed Defect

    DefectsConfirmed --> CatalogLookup: Match Against Repair Catalog
    CatalogLookup --> Tier3Calculated: All Defects Verified In Catalog
    CatalogLookup --> ZeroFabricationTrigger: Any Defect Unverified / Missing

    ConfirmedUndamaged --> FinalAssembly: Adjusted Price = Base Price
    Tier3Calculated --> FinalAssembly: Emit Deducted Price Range
    ZeroFabricationTrigger --> FinalAssembly: Adjusted Price = None

    PerceptionUnavailable --> FinalAssembly: Tier 1 Only + Warning
    FinalAssembly --> [*]
```

---

## 5. Guardrails for External & Auxiliary Services

### 5.1 Gemini Natural Language Narrative Assistant (Optional)
- Operates strictly as a communicative explanation layer with zero pricing authority.
- Strictly forbidden from recalculating prices, inventing defects, or modifying confidence intervals.
- Falls back to a deterministic, auditable markdown template if `GEMINI_API_KEY` is missing or quota is exhausted.

### 5.2 Sightengine Image Authenticity Screening (Optional)
- Operates as a non-blocking advisory check with a strict 3-second timeout.
- Advisory score $\ge 0.85$ flags the image for human inspection; never aborts the appraisal pipeline.
