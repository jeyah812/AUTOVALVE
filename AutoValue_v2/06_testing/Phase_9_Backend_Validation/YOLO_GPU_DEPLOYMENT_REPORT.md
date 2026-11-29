# YOLO & Google Colab T4 GPU Deployment Assessment Report

**Selected One-Day Demo Strategy:** **Local CPU Inference via Authentic `models/cardd_best.pt` (with Preserved Offline Colab T4 Verification Notebook)**  
**Local Hardware Observed:** Windows 10 AMD64 (Ryzen 5 5600H CPU), `torch 2.15.0+cpu`, `cuda_available = False`  
**Live Colab T4 Session Status in Current Run:** **NOT ACCESSIBLE FROM LOCAL AGENT** (no interactive Colab OAuth session / plugin account configured on workstation)

---

## 1. Inspected Artifacts & Checkpoint Provenance

1. **Colab Verification & Training Notebooks:**
   - [AutoValue_YOLO11_Verification.ipynb](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_YOLO11_Verification.ipynb) (`19` cells): Mounts Google Drive, hashes checkpoint against `dacbca41...`, verifies 6 CarDD classes, benchmarks GPU latency.
   - [AutoValue_Demo_FIXED.ipynb](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_Demo_FIXED.ipynb) (`10` cells): Legacy Gradio Colab demo notebook.
   - Historical + Phase 7A Colab T4 Records ([YOLO_REAL_INFERENCE_REPORT.md](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/YOLO_REAL_INFERENCE_REPORT.md), [CARDD_DATA_AUDIT.md](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/02_data_audit/CARDD_DATA_AUDIT.md)): Authentic `cardd_yolo11s_baseline` trained on NVIDIA Tesla T4 (`50` epochs, `mAP@50 = 0.750` on `374` `test2017` images, pure GPU forward latency `9.5 ms`); Phase 7A adapter smoke test verified on Colab Tesla T4 (`cuda:0`, `phase7a_adapter_smoke_test.json`, warm latency `~20 ms`) plus `20`-image Drive sample (`mean wall-clock call = 1749.28 ms`).
2. **Local Authentic Checkpoint Activated:**
   - File: `models/cardd_best.pt` (`19,163,546` bytes)
   - Verified SHA-256: `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`
   - Verified Classes: `{0: 'dent', 1: 'scratch', 2: 'crack', 3: 'glass_shatter', 4: 'lamp_broken', 5: 'tire_flat'}`
3. **Generic COCO Rejections Verified:**
   - `models/best.pt` and `models/yolo11s.pt` (`SHA-256: 85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5`) both fail `verify_checkpoint_sha256()` and return `None` in `api_app._build_optional_damage_service()`.

---

## 2. Deployment Architecture Decision for One-Day Demo

| Option | Reliability for 1-Day Live Demo | Latency | Operational Risks | Decision |
| :--- | :--- | :--- | :--- | :--- |
| **A. Colab-hosted Inference API + Tunnel (ngrok / cloudflared)** | **Low / Fragile** | ~20–60 ms GPU + network RTT | Free Colab runtimes disconnect on ~90 min idle / 12h cap or GPU quota exhaustion; requires managing ephemeral URLs & bearer tokens | **Rejected for primary backend** |
| **B. Batch Colab Inference + JSON Transfer** | Medium (static only) | N/A live | Breaks interactive multi-image uploads during live demo | **Rejected** |
| **C. Local CPU Inference with `.env` + `models/cardd_best.pt`** | **High (Deterministic & Self-Contained)** | Warm steady-state: **156.15–287.50 ms/img** (first call warmup: **6.28 s**) | ~10x slower per frame than T4 GPU; completely eliminates session expiry & tunnel drops | **SELECTED** |

### Why Colab Runtime Expiration Matters
Free Google Colab Tesla T4 sessions do **not** provide persistent production hosting: runtimes recycle automatically on browser inactivity (~90 minutes), hit hard maximum durations (~12 hours) or usage caps, and drop ephemeral tunnel URLs on restart. Because the authentic `cardd_best.pt` checkpoint is now physically verified on disk, running FastAPI + `UltralyticsYoloAdapter(..., device="cpu")` locally guarantees zero external outage risk during live demonstration while preserving identical CarDD predictions, bounding boxes, and SHA-256 provenance.

---

## 3. Credential Isolation Verification

- `.env` stays local and excluded by `.gitignore`.
- `AUTOVALUE_CARDD_CHECKPOINT_PATH`, `AUTOVALUE_CARDD_DEVICE=cpu`, `GEMINI_API_KEY`, and `GEMINI_MODEL_ID` exist solely in the backend environment.
- No inference tokens, Colab secrets, or Gemini keys appear in React/Vite source files, build bundles, or `Phase_9_Backend_Validation/` evidence artifacts.
