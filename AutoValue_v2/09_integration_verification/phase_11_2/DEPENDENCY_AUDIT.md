# Phase 11.2 — Python Dependency Audit (`DEPENDENCY_AUDIT.md`)

**Manifest Created:** [requirements.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/requirements.txt)  
**Python Environment Inspected:** Python `3.11.9` (Windows)

---

## 1. Direct Backend Dependencies (AST Import Scan + Verified Pinned Versions)

An AST import scan across all files in `AutoValue_v2/05_backend/*.py` and `AutoValue_v2/05_backend/tests/*.py` confirmed third-party imports resolve to the 18 pinned packages below:

| Category | Package | Pinned Version | Used By |
|---|---|---|---|
| **API & Async** | `fastapi` | `0.165.0` | `api_app.py` |
| | `uvicorn` | `0.54.0` | ASGI runtime server |
| | `pydantic` | `2.13.4` | All schema contracts |
| | `anyio` | `4.14.2` | Thread-pool offload (`api_app.py`) |
| | `python-dotenv` | `1.2.3` | `.env` backend-only loading |
| | `python-multipart` | `0.0.34` | FastAPI multipart `UploadFile` / `Form` parsing |
| **Pricing Engine** | `catboost` | `1.2.10` | `catboost_price_model.pkl` inference |
| | `scikit-learn` | `1.9.0` | `ColumnTransformer` / `Pipeline` preprocessing |
| | `pandas` | `2.3.3` | Feature alignment DataFrame |
| | `numpy` | `2.4.2` | `np.nan`, `np.expm1`, numerical checks |
| | `joblib` | `1.5.3` | CatBoost pipeline artifact loading |
| **Damage Perception** | `pillow` | `13.0.0` | Image magic/header verification & tests |
| | `torch` | `2.15.0` | Ultralytics PyTorch inference backend |
| | `torchvision` | `0.29.2` | Vision operators required by YOLO stack |
| | `ultralytics` | `8.4.216` | CarDD YOLO11s adapter |
| **Multimodal LLM** | `google-genai` | `3.6.1` | Gemini preliminary, assessment, and final services |
| **Verification** | `httpx` | `0.28.1` | FastAPI `TestClient` transport |
| | `pytest` | `9.2.0` | Automated test runner |

---

## 2. Environment Check (`python -m pip check`)

Executing `python -m pip check` in the global Windows environment reported:
- **Zero dependency conflicts** across any of AutoValue v2's 18 direct packages.
- **3 unrelated global workspace conflicts** (all from legacy/non-AutoValue packages intentionally omitted from `requirements.txt`):
  - `gradio 4.44.1 has requirement pillow<11.0,>=8.0, but you have pillow 13.0.0.`
  - `gradio-client 1.3.0 has requirement websockets<13.0,>=10.0, but you have websockets 17.4.`
  - `streamlit 1.54.0 has requirement pillow<13,>=7.1.0, but you have pillow 13.0.0.`
- **Recommendation for Fresh Clones:** Install into an isolated `venv` (`python -m venv .venv`) using `pip install -r AutoValue_v2/05_backend/requirements.txt` so global legacy tools (`gradio`, `streamlit`) do not interfere.

---

## 3. Separate Model Artifact Provisioning

Binary checkpoints are not installed via `pip` and remain separately documented in [AutoValue_v2/05_backend/README.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/README.md):
- `models/catboost_price_model.pkl` (SHA-256 `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`)
- `models/cardd_best.pt` (SHA-256 `dacbca41954fb5d836a3a975fd0fd8bc4b5f8df75b7ce5315359ea74936ddeca`)
