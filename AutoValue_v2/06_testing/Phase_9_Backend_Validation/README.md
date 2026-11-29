# Phase 9 Backend Validation & Authentic CarDD Activation Evidence

This directory stores verified outputs, execution logs, test matrices, model evaluation CSVs, annotated CPU predictions, and architecture status reports for **AutoValue India — Phase 9 Backend Validation**.

## Directory Structure

- [BACKEND_STATUS_REPORT.md](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/BACKEND_STATUS_REPORT.md) — Current backend component health, live FastAPI smoke test results, Gemini live vs fallback findings, and frozen-code verification.
- [TEST_EXECUTION_REPORT.md](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/TEST_EXECUTION_REPORT.md) — Summary of all **274 executed pytest cases** (`213` baseline preserved + `61` new Phase 9 cases across 10 categories) and exact results.
- [YOLO_GPU_DEPLOYMENT_REPORT.md](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/YOLO_GPU_DEPLOYMENT_REPORT.md) — Honest Colab Tesla T4 GPU vs local CPU assessment, checkpoint cryptographic provenance, runtime expiration analysis, and one-day demo integration decision.
- [MODEL_EVALUATION_REPORT.md](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/MODEL_EVALUATION_REPORT.md) — Live CPU inference evaluation across all **9 unique local vehicle images**, latency breakdown, failure/caveat audit, and explicit distinction from historical CarDD benchmarks.
- `test_results/`:
  - [pytest_results.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/pytest_results.txt)
  - [test_case_matrix.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/test_case_matrix.csv)
  - [api_smoke_results.json](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/test_results/api_smoke_results.json)
- `yolo_evaluation/`:
  - [per_image_predictions.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/yolo_evaluation/per_image_predictions.csv)
  - [class_distribution.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/yolo_evaluation/class_distribution.csv)
  - [inference_latency.csv](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/yolo_evaluation/inference_latency.csv)
  - `annotated_images/` — 9 annotated JPEG outputs rendered from live `cardd_best.pt` CPU detections.
- `logs/`:
  - [backend_startup.log](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/logs/backend_startup.log)
  - [inference_log.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/logs/inference_log.txt)
- `environment/`:
  - [environment_report.txt](file:///c:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_testing/Phase_9_Backend_Validation/environment/environment_report.txt) *(no secrets, tokens, or `.env` values included)*
