# AutoValue v2 — Technical Decisions & Governance Architecture

## 1. Architectural Principles & System Design

```
+---------------------------------------------------------------------------------------------------+
|                                 AutoValue Multimodal Architecture                                  |
+------------------------------------+----------------------------------+---------------------------+
|               TIER 1               |              TIER 2              |          TIER 3           |
|    Tabular Market Baseline (ML)    |    Visual Defect Log (Vision)    |   Repair Offset (Catalog) |
|  - CatBoost Pipeline (11 features) |  - YOLO11s CarDD (6 classes)     |  - Traceable Workshop Cat |
|  - Log-Price Inversion: expm1()    |  - Multi-View Candidate Matching |  - Zero Price Fabrication |
|  - Intact Statistical Valuation    |  - Human-in-the-Loop Confirmation|  - Status: Unavailable    |
+------------------------------------+----------------------------------+---------------------------+
                                                  |
                                                  v
                     +---------------------------------------------------------+
                     |           Tier 4: Gemini AI Narrative Auditor           |
                     |  - Explains verified objective model outputs            |
                     |  - Standby Fallback if GEMINI_API_KEY is not configured |
                     +---------------------------------------------------------+
```

---

## 2. Key Technical Decisions (ADR Record)

### ADR-001: Strict Separation of Three Valuation Tiers
- **Context:** Previous naive approaches attempted to deduct an arbitrary percentage from predicted vehicle price based on bounding box counts.
- **Decision:** Explicitly decouple:
  1. *Tier 1:* Statistical market value of the vehicle assuming intact, undamaged baseline condition (CatBoost Regressor).
  2. *Tier 2:* Transparent visual perception log documenting detected physical defects across camera views with human-in-the-loop review.
  3. *Tier 3:* Indicative repair cost offset derived strictly from traceable reference catalogs, NOT market value depreciation.
- **Rationale:** Physical repair cost is NOT equivalent to resale value depreciation. Conflating visual defects with statistical market depreciation produces ungrounded, indefensible valuations.

### ADR-002: Zero Price Fabrication Policy
- **Context:** Without empirical workshop rate cards covering all defect severities, any numeric price reduction is speculative.
- **Decision:** When traceable repair cost sources are missing for any confirmed defect class, the system explicitly reports:
  `Status: Repair estimate unavailable` and sets `min_adjusted_price = None`, `max_adjusted_price = None`.
- **Rationale:** Strict adherence to research integrity standards; prevents the algorithm from misleading buyers or sellers with fabricated estimates.

### ADR-003: Strict 6-Class CarDD Schema Validation
- **Context:** Generic YOLO checkpoints pre-trained on MS COCO (80 classes including `person`, `dog`, `cup`) fail to detect automotive structural damage.
- **Decision:** Enforce strict mathematical set equality on YOLO class dictionaries:
  $$\text{Model Classes} \equiv \{\text{dent}, \text{scratch}, \text{crack}, \text{glass\_shatter}, \text{lamp\_broken}, \text{tire\_flat}\}$$
  Any missing class, extra class, or non-matching index triggers immediate rejection. Subset validation is prohibited.
- **Rationale:** Prevents silent model substitution and guarantees perception fidelity.

### ADR-004: Log-Price Target Scaling & Inversion
- **Context:** Used-car selling prices exhibit severe positive right-skewness spanning multiple orders of magnitude (₹ 50,000 to ₹ 5,000,000+).
- **Decision:** Tabular regressors are trained on the target $y = \ln(1 + \text{selling\_price})$. Model outputs must be mathematically inverted using:
  $$\widehat{\text{Price}}_{\text{INR}} = \exp(\widehat{y}) - 1 = \text{np.expm1}(\widehat{y})$$
- **Rationale:** Normalizes residual variance and prevents exponential distortion on budget vehicles.

### ADR-005: Gemini Gen AI Standby Fallback Architecture
- **Context:** External LLM APIs can encounter network timeouts, quota limits, or missing API keys.
- **Decision:** The Gemini explanation assistant is isolated as an asynchronous explanation layer. If `GEMINI_API_KEY` is not found or fails, the module gracefully returns a Markdown standby advisory.
- **Rationale:** Guarantees 100% operational reliability for core tabular pricing and YOLO defect perception without hard external dependencies.

### ADR-006: Idempotent Starlette & Gradio Compatibility Guards
- **Context:** In Gradio 4.44+ and Starlette, repeated notebook cell execution can lead to wrapper recursion depth errors (`RecursionError: maximum recursion depth exceeded`) or boolean JSON schema iteration crashes.
- **Decision:** Implement class-level sentinel flags (`_autovalue_original_template_response`, `_autovalue_original_json_schema_to_python_type`) ensuring wrapper patching occurs exactly once across runtime executions.
- **Rationale:** Ensures clean, crash-free execution in Google Colab and local interactive environments.
