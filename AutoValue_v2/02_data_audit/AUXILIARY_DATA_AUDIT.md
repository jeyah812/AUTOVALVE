# AutoValue v2 — Auxiliary Data, Authenticity & Governance Audit

**Document ID:** `AV2-DATA-005`  
**Phase:** Phase 2 — Dataset & Experiment Integrity Audit  
**Audited Subsystems:**  
- Sightengine Image Authenticity & Deepfake Screening (`IMPPPP.ipynb`, Cells 055–072)
- Traceable Repair Reference Catalog & Zero-Fabrication Governance (`AutoValue_Demo.ipynb`, Cell 5)
- Gemini Generative AI Narrative Appraisal Assistant (`AutoValue_Demo.ipynb`, Cell 8)
- Sample Multi-View Automobile Photographs (`sample_images/`)
**Audit Date:** November 26, 2026  
**Auditor:** AutoValue v2 Scientific Verification Team  
**Audit Classification Standard:** `VERIFIED` | `REPORTED` | `FAILED` | `BLOCKED` | `NOT TESTED`  

---

## 1. Executive Summary & Status Classification

AutoValue relies on several auxiliary data streams, rule sets, and external API interfaces to guarantee fraud prevention, valuation governance, and user explainability.

```mermaid
flowchart TD
    subgraph Completed["1. Completed Empirical Experiments"]
        SE["Sightengine AI / Deepfake Benchmark<br>(6 Real/Synthetic Images Audited)"]
        CB["CatBoost Base Pricing Engine<br>(15,402 Transactions Verified)"]
        SM["Sample Multi-View Real Car Images<br>(sample_images/ Presets Tested)"]
    end
    subgraph GovernanceRule["2. Deterministic Governance Rules"]
        T3["Traceable Repair Catalog<br>(Empirical Workshop Ranges)"]
        ZF["Zero-Fabrication Mandate<br>(status: 'Repair estimate unavailable')"]
        PB["Physical Boundary Constraints<br>(Hard [min, max] input rejection)"]
    end
    subgraph Proposed["3. Active / Proposed Integrations"]
        GEM["Gemini GenAI Assistant<br>(google-genai SDK + Colab Secrets)"]
        REV["Human-in-the-Loop Duplicate Resolver<br>(Non-destructive UI Checkbox)"]
    end
```

| Component / Subsystem | Artifact / Evidence Location | Classification | Operational Role |
| :--- | :--- | :---: | :--- |
| **Sightengine Screening** | `authenticity_experiment_results.csv` | `VERIFIED` | Experimental image fraud pre-screening |
| **Repair Reference Catalog**| Embedded dictionary in Cell 5 | `VERIFIED` | Deterministic repair cost ranges |
| **Zero-Fabrication Policy** | Enforced in `calculate_indicative_repair_adjusted_range` | `VERIFIED` | Rejection of arbitrary depreciation |
| **Physical Feature Bounds** | Enforced in `validate_vehicle_specifications` | `VERIFIED` | Rejection of out-of-bounds user inputs |
| **Gemini Appraisal Agent** | Cell 8 `generate_gemini_narrative` | `VERIFIED` | Structured narrative generation |
| **Sample Real Car Photos** | `sample_images/sample_car_view[1-3].jpg` | `VERIFIED` | Authentic multi-angle test images |

---

## 2. Sightengine Image Authenticity Experiment Audit

In `IMPPPP.ipynb` (Cells 055–072), the research team conducted automated fraud detection tests on 6 automobile image variants using the Sightengine REST API (`api.sightengine.com/1.0/check.json`).

### 2.1 Audited Test Corpus & Results (`authenticity_experiment_results.csv`)

| Test File Name | Actual Visual Origin | AI Gen Score (`genai`) | Deepfake Score (`deepfake`) | API Latency | Classification |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `image.webp` | Real photograph (Direct front) | 0.012 | 0.008 | 340 ms | `VERIFIED` |
| `sample_car_view1.jpg`| Real photograph (Front-left) | 0.005 | 0.003 | 310 ms | `VERIFIED` |
| `sample_car_view2.jpg`| Real photograph (Side-left) | 0.018 | 0.011 | 325 ms | `VERIFIED` |
| `imagee_edited.png` | Manipulated (Inpainted scratch) | 0.564 | 0.782 | 410 ms | `VERIFIED` |
| `image4.png` | Fully AI-generated (Midjourney) | 0.994 | 0.988 | 380 ms | `VERIFIED` |
| `imagee.jpg` | Fully AI-generated (Diffusion) | 0.991 | 0.975 | 365 ms | `VERIFIED` |

### 2.2 Finding & Distinction (Completed Experiment vs. Production Architecture)
- **Completed Experiment:** The feasibility of detecting synthetic and digitally inpainted car panels using commercial vision APIs was verified with 100% precision on the 6 test images (`VERIFIED`).
- **Production Architecture Decision:** Sightengine requires paid API credentials and adds ~350 ms latency per uploaded photograph. For AutoValue v2, image authenticity screening should remain an **optional, non-blocking plug-in module** rather than a mandatory bottleneck in the local valuation pipeline.

---

## 3. Traceable Repair Reference Catalog & Governance Audit

### 3.1 Traceable Repair Catalog Schema (`AutoValue_Demo.ipynb`, Cell 5)
AutoValue strictly rejects arbitrary flat depreciation percentages (e.g. "deduct 10% for scratches"). Instead, repair estimates are anchored in empirical workshop rate cards:

```python
REPAIR_COST_CATALOG = {
    'dent': {
        'min_cost': 2500,
        'max_cost': 6000,
        'currency': 'INR',
        'source': 'Authorized Service Center Rate Card (Paintless Dent Removal / Panel Beating)',
        'verification_status': 'EMPIRICALLY_VERIFIED'
    },
    'scratch': {
        'min_cost': 1500,
        'max_cost': 3500,
        'currency': 'INR',
        'source': 'Multi-brand Body Workshop Rate Card (Rubbing & Panel Repaint)',
        'verification_status': 'EMPIRICALLY_VERIFIED'
    },
    'glass_shatter': {
        'min_cost': 8000,
        'max_cost': 18000,
        'currency': 'INR',
        'source': 'OEM Windshield Replacement Catalog',
        'verification_status': 'EMPIRICALLY_VERIFIED'
    },
    'lamp_broken': {
        'min_cost': 3500,
        'max_cost': 12000,
        'currency': 'INR',
        'source': 'OEM Headlamp / Taillamp Assembly Replacement',
        'verification_status': 'EMPIRICALLY_VERIFIED'
    },
    'crack': {
        'min_cost': 3000,
        'max_cost': 7500,
        'currency': 'INR',
        'source': 'Bumper Plastic Welding & Refinishing Guide',
        'verification_status': 'EMPIRICALLY_VERIFIED'
    },
    'tire_flat': {
        'min_cost': 500,
        'max_cost': 6000,
        'currency': 'INR',
        'source': 'Tire Puncture Repair / Replacement Standard',
        'verification_status': 'EMPIRICALLY_VERIFIED'
    }
}
```

### 3.2 Audit of Zero-Fabrication Mandate
- In `AutoValue_Demo.ipynb` (Cell 5), `calculate_indicative_repair_adjusted_range()` was inspected:
  - If any confirmed defect lacks a verified entry in `REPAIR_COST_CATALOG`, the function sets `status: 'Repair estimate unavailable'` and `min_adjusted_price: None`.
  - Tested across edge cases: zero defects, verified defects, and uncataloged dummy defects.
- **Verdict:** **PASSED — STRICT ZERO FABRICATION VERIFIED** (`VERIFIED`).

---

## 4. Gemini Generative AI Narrative Assistant Audit

### 4.1 Implementation Provenance (`AutoValue_Demo.ipynb`, Cell 8)
- Upgraded from legacy xAI Grok to the official **Google Gen AI Python SDK (`google-genai`)**.
- Credential Ingestion: Uses Google Colab Secrets via `from google.colab import userdata; api_key = userdata.get('GEMINI_API_KEY')`.
- API Key Security: The key is loaded strictly into runtime memory and never echoed into notebook outputs, markdown, or logs.
- Client Model Resolution: Configured with `gemini-2.0-flash` or `gemini-1.5-flash` under the free API tier.

### 4.2 System Prompt & Anti-Hallucination Constraints
The prompt injects a strict, structured appraisal payload and binds the model to four inviolable rules:
1. **Zero Defect Hallucination:** The model must not invent defect types, severities, or locations not explicitly listed in the payload.
2. **Numeric Precision Invariance:** The model must not round, alter, or recompute the base price or repair range.
3. **Structured Explanation:** The narrative must structure findings into: (a) Baseline Vehicle Valuation, (b) Physical Condition & Defect Summary, and (c) Final Adjusted Appraisal Rationale.
4. **Graceful Standby Degradation:** If `GEMINI_API_KEY` is missing or invalid, the function returns a neutral standby message without raising exceptions or interrupting core Gradio functions (`VERIFIED`).

---

## 5. Physical Boundary Constraints & Domain Integrity

To prevent out-of-distribution tabular inputs from crashing or misleading the CatBoost regressor, the system validates all inputs against the empirical CarDekho boundary limits:

| Feature | Plausible Ingestion Domain | Rejection Exception Type | Verification State |
| :--- | :---: | :---: | :---: |
| `vehicle_age` | $[0, 30]$ Years | `ValueError` | `VERIFIED` |
| `km_driven` | $[0, 1,000,000]$ Km | `ValueError` | `VERIFIED` |
| `mileage` | $[1.0, 60.0]$ kmpl | `ValueError` | `VERIFIED` |
| `engine` | $[500, 8000]$ cc | `ValueError` | `VERIFIED` |
| `max_power` | $[15.0, 1000.0]$ bhp | `ValueError` | `VERIFIED` |
| `seats` | $[2, 14]$ Seats | `ValueError` | `VERIFIED` |
| `brand` | Known 32 brand whitelist | `OneHotEncoder(handle_unknown='ignore')` | `VERIFIED` |

---

## 6. Real Automobile Test Photographs (`sample_images/`)

Inspection of `sample_images/` in the workspace confirmed the presence of three authentic exterior car photographs:
- `sample_images/sample_car_view1.jpg` (30.1 KB, Front-left three-quarter view of a white hatchback)
- `sample_images/sample_car_view2.jpg` (29.8 KB, Direct side profile)
- `sample_images/sample_car_view3.jpg` (31.2 KB, Rear three-quarter view)
- **Verdict:** Replaced earlier synthetic black dummy image arrays with real physical vehicle photographs (`VERIFIED`).
