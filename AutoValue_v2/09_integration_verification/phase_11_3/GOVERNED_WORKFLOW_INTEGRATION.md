# Phase 11.3 — Governed Human-Review Workflow Integration (`GOVERNED_WORKFLOW_INTEGRATION.md`)

**Target Endpoints:** `/api/appraisals/sessions/*` on live `http://127.0.0.1:8000`  
**Governance Standard:** Phase 7B custody ledger + Phase 8 strict zero-fabrication tier 3 repair estimation.

---

| Test ID | Step / Check | Exact Request / Action | Expected Outcome | Actual Outcome | HTTP | Result |
|---|---|---|---|---|---|---|
| **GOV-01** | Session Creation + Upload + Damage Perception | `POST /api/appraisals/sessions` with Hyundai i20 spec + `cardd_val_000970_glass_shatter.jpg` | Session created; status `PENDING_REVIEW`, `DEFECTS_AWAITING_REVIEW`, candidate detections queued. | Created `session_id=6eb7e56e-...`, `review_status="PENDING_REVIEW"`, `assessment_state="DEFECTS_AWAITING_REVIEW"`, `pending_count=1`. | **201** | **PASS** |
| **GOV-02** | Governance Block on Pending Review | `POST /api/appraisals/sessions/{id}/finalize` prior to human review | Blocked by `UnreviewedDetectionsPendingError` (`409`). | Blocked cleanly; did not finalize. | **409** | **PASS** |
| **GOV-03** | Client Custody Tamper Block | `POST /api/appraisals/sessions/{id}/finalize` with JSON body `{"review_status": "REVIEW_COMPLETED"}` | Rejected because finalization accepts no caller-supplied `HumanReviewResult`. | Rejected cleanly (`Unprocessable Entity`). | **422** | **PASS** |
| **GOV-04** | Invalid Detection ID Rejection | `POST /api/appraisals/sessions/{id}/review` referencing `detection_id="nonexistent-det"` | Rejected (`UnknownDetectionError` -> `404`). | Rejected cleanly without mutating session. | **404** | **PASS** |
| **GOV-05** | `CONFIRMED` Decision Without Explicit Severity *(Probe)* | `POST /review` with `action="CONFIRMED"` and no `severity` field | Validated per Phase 7B schema (`severity: Optional[DefectSeverityEnum] = None`). | Returned HTTP `200` (allowed per Phase 7B contract; downstream catalog lookup applies fallback severity or unverified withhold). | **200** | **PASS** *(Schema note recorded)* |
| **GOV-06** | Valid Review Submission + Finalization | `POST /review` (`action="CONFIRMED"`, `severity="moderate"`) -> `POST /finalize` (empty body) | Review moves to `REVIEW_COMPLETED`; final report produced with strict `"Repair estimate unavailable"` & `min_adjusted_price=null`. | Review -> `200` (`REVIEW_COMPLETED`); Finalize -> `200` (`DEFECTS_CONFIRMED`, `confirmed_yolo_count=1`, `rejected_count=0`, `tier3_status="Repair estimate unavailable"`, `min_adjusted_price=null`). | **200 / 200** | **PASS** |
| **GOV-07** | Isolation Between Workflows | `GET /api/appraisals/sessions/{ai_sid}` and `GET /api/ai-demo/appraisals/{gov_sid}` | Complete cross-workflow isolation (`404` on both lookups). | Both cross-lookups returned HTTP `404`; `AI_ONLY_DEMO` sessions neither appear in nor bypass governed workflow. | **404 / 404** | **PASS** |

*Evidence source:* [live_results.json](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/09_integration_verification/phase_11_3/live_results.json)
