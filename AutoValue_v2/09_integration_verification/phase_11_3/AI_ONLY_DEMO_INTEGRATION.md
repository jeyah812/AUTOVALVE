# Phase 11.3 — `AI_ONLY_DEMO` Live Integration Report (`AI_ONLY_DEMO_INTEGRATION.md`)

**Target Endpoint:** `POST http://127.0.0.1:8000/api/ai-demo/appraisals` (and isolated outage instance on `:8001`)  
**Models Active:** CatBoost (`catboost_price_model_v1_0191ad31`), Authentic CarDD YOLO11s (`dacbca41...`, CPU), Live `.env` Gemini key.

---

## Scenario A — Normal Appraisal (`2` CarDD Validation Photos)

| Test ID | Preconditions | Action | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **AI-A1** | Live server on `:8000` with `.env` key | `POST /api/ai-demo/appraisals` with Maruti Swift spec + `cardd_val_000970_glass_shatter.jpg` & `cardd_val_001193_crack.jpg` | CatBoost baseline + CarDD detections + live Gemini assessment (or clear fallback) + provisional valuation & provenance fields. | CatBoost ₹583,621.01; 3 YOLO detections; live failover notice: primary `gemini-3.8-flash` unavailable -> served live via `gemini-3.5-flash-lite`; all 3 items `assessment_source="gemini_live"`, `deduction_basis="gemini_live"`, `has_fallback=false`, deduction ₹14,000.00, provisional value ₹569,621.01. | **201** | **PASS** *(Finding: primary `gemini-3.8-flash` unavailable live -> automatic failover worked)* |

---

## Scenario B — Multiple Image Batches (`>6` Photos) & Duplicate Graph Probes

| Test ID | Preconditions | Action | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **AI-B1** | Live server on `:8000` | `POST /api/ai-demo/appraisals` with **8** unique JPEGs (`6` CarDD validation images + `sample_car_view1.jpg`, `sample_car_view2.jpg`) | Chunked into `[6, 2]`, every candidate retains originating `source_image_id`, no silent truncation. | Processed all 8 images (`batch_1` + `batch_2` failover to `gemini-3.5-flash-lite`); `7` YOLO detections across both batches including `sample_car_view1.jpg` & `sample_car_view2.jpg`; `all_origin_images_linked=true`; Gemini even marked `sample_car_view2.jpg` duplicate of `sample_car_view1.jpg` cleanly. | **201** | **PASS** |
| **AI-B2** | Deterministic Gemini stub over 8-image `[6, 2]` split | Cross-batch duplicate `det-b2-7` (batch 2) -> `duplicate_of_damage_id="det-b1-1"` (batch 1) | Accepted `GEMINI_LIVE`, `parsed_valid=true`, duplicate deduction suppressed. | `status=GEMINI_LIVE`, `parsed_valid=true`, `duplicate_suppressed_count=1`, `deduction_inr=6500.0`. | N/A | **PASS** |
| **AI-B3** | Deterministic Gemini stub over 8-image `[6, 2]` split | Cross-batch cycle `det-1 -> det-7 -> det-1` | Cycle rejected (`parsed_valid=false`), reverted to `heuristic_fallback`. | `status=FALLBACK_DETERMINISTIC`, `parsed_valid=false`, `all_heuristic_fallback=true`, warning citing cycle across `['p11-det-1', 'p11-det-7']`. | N/A | **PASS** |

---

## Scenario C — No Detected Damage (`ZERO_DETECTIONS_LOGGED`)

| Test ID | Preconditions | Action | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **AI-C1** | Clean vehicle view `sample_car_view3.jpg` | `POST /api/ai-demo/appraisals` | If YOLO finds 0 defects naturally, status is `ZERO_DETECTIONS_LOGGED`, 0 assessments, ₹0 deduction. | `detection_status="ZERO_DETECTIONS_LOGGED"`, `detection_count=0`, `assessments_count=0`, `total_deduction_inr=0.0`. | **201** | **PASS** |
| **AI-C2** | Clean `256x192` neutral PNG | `POST /api/ai-demo/appraisals` | `ZERO_DETECTIONS_LOGGED`, `deduction_basis="none"`, ₹0 deduction. | `detection_status="ZERO_DETECTIONS_LOGGED"`, `detection_count=0`, `assessments_count=0`, `deduction_basis="none"`, `total_deduction_inr=0.0`. | **201** | **PASS** |

---

## Scenario D — Invalid Uploads (`:8000`)

| Test ID | Preconditions | Invalid Input | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **AI-D1** | Live `:8000` | Unsupported `.txt` (`notes.txt`, `text/plain`) | Controlled `422` validation error. | Returned JSON error (`cannot identify image file`). | **422** | **PASS** |
| **AI-D2** | Live `:8000` | Corrupt JPEG bytes | Controlled `422` validation error. | Returned JSON error (`Truncated File Read`). | **422** | **PASS** |
| **AI-D3** | Live `:8000` | `13` PNG files (`> 12` limit) | HTTP `413 Payload Too Large`. | Rejected early (`Too many uploaded images (13); maximum allowed is 12.`). | **413** | **PASS** |
| **AI-D4** | Live `:8000` | Single file `15 MiB + 128 B` | HTTP `413 Payload Too Large`. | Rejected early (`exceeds 15728640 byte limit`). | **413** | **PASS** |
| **AI-D5** | Live `:8000` | `5 x 13 MiB` batch (`> 60 MiB` total) | HTTP `413 Payload Too Large`; prior sessions intact (`GET` -> `200`). | Rejected via `Content-Length` pre-check (`exceeds maximum 62914560 byte upload limit`); prior session `AI-A1` still returned `200`. | **413** | **PASS** |

---

## Scenario E — Controlled Gemini Failure & Mixed Explanation

| Test ID | Preconditions | Action | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **AI-E1** | Isolated second Uvicorn `:8001` launched with env `GEMINI_API_KEY=""` (`.env` untouched) | `POST /api/ai-demo/appraisals` with `cardd_val_000970_glass_shatter.jpg` | `FALLBACK_DETERMINISTIC`, `deduction_basis="heuristic_fallback"`, `has_fallback=true`, explicit non-empirical warning; no workshop quote claim. | Returned exact `FALLBACK_DETERMINISTIC`, `deduction_basis="heuristic_fallback"`, `has_fallback=true`, `validation_notes` and fallback Markdown stating non-empirical heuristic fallback unverified by workshop. | **201** | **PASS** |
| **AI-E2** | In-process deterministic probe (`live` + omitted heuristic item) | Compute valuation & `generate_final_explanation()` fallback Markdown | `deduction_basis="mixed"`, `has_fallback=true`, explicit mixed & non-verified notice. | `deduction_basis="mixed"`, `has_fallback=true`, `validation_notes` + Markdown explicitly contain `"mixed"` and `"non-verified"`. | N/A | **PASS** |
