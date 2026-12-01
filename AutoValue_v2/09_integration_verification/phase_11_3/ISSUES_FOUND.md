# Phase 11.3 — Issues & Blockers Found (`ISSUES_FOUND.md`)

Per Phase 11.3 strict rules, zero source code or configuration files were modified to fix these findings during this verification-only phase.

---

## 1. Blocker — Live Chrome Remote Debugging Unavailable (`BLK-01`)
- **Area:** Frontend Interactive Browser Walkthrough (`FRONTEND_INTEGRATION.md`, `FE-02`)
- **Symptom / Error:**  
  `Could not connect to Chrome. Check if Chrome is running and remote debugging is enabled by going to chrome://inspect/#remote-debugging. Cause: Could not find DevToolsActivePort for chrome at C:\Users\Harshini Darshan\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`
- **Impact:** Live Chrome DevTools verification of UI forms, file uploads, CORS from browser, loading/error banners, and interactive governed human review controls is **BLOCKED** (only Vite startup, production `vite build`, and live backend HTTP API calls were executed).

---

## 2. Live External Model Finding — `gemini-3.8-flash` Unavailable Live, Served via Failover (`INF-01`)
- **Area:** Multimodal Gemini Integration (`AutoValue_v2/05_backend/ai_only_gemini_service.py` / `.env` `GEMINI_MODEL_ID`)
- **Reproduction Steps:** Execute live `POST /api/ai-demo/appraisals` against `127.0.0.1:8000` with configured `.env` key and `GEMINI_MODEL_ID=gemini-3.8-flash` (Scenario A and Scenario B).
- **Expected Behavior:** Primary configured model `gemini-3.8-flash` serves multimodal requests directly.
- **Actual Behavior:** Primary calls to `gemini-3.8-flash` failed remotely; automatic retry/failover served both Scenario A (`assessment_model_used="gemini-3.5-flash-lite"`) and Scenario B (`batch_1` & `batch_2` via `gemini-3.5-flash-lite`), returning HTTP `201` with notice: `"Primary model 'gemini-3.8-flash' was unavailable; served live via 'gemini-3.5-flash-lite'."`
- **Impact:** Failover works cleanly without user failure, though primary attempts add retry latency before falling over to `gemini-3.5-flash-lite`.

---

## 3. Integration UI Gap — Additive Provenance Fields Not Yet Surfaced as Badges in Frontend (`ISS-FE-01`)
- **Locations:**
  - `AutoValue_v2/06_frontend/src/api/types.ts` (`AiDamageAssessmentItem`, `AiProvisionalValuation`)
  - `AutoValue_v2/06_frontend/src/components/appraisal/AiDemoReportStep.tsx` (lines 166–178, 254–340)
- **Expected Behavior:** When Phase 10/11.2 backend emits `deduction_basis` (`"none" | "gemini_live" | "heuristic_fallback" | "mixed"`), `has_fallback_heuristic_estimates`, and item-level `assessment_source`, the UI clearly distinguishes live vs heuristic items even inside a partial/mixed response (`status === "GEMINI_LIVE"` overall).
- **Actual Behavior (Static Inspection):** `AiDemoReportStep.tsx` displays `GeminiStatusPill` (`damage_assessment.status`), `damage_assessment.notice`, and `pv.validation_notes` (so mixed prose validation notes *are* displayed), **but** does not yet define or render dedicated badges for `deduction_basis` (`mixed` / `heuristic_fallback`) or per-defect `assessment_source`.

---

## 4. Schema Observation — `CONFIRMED` Decision Allows Optional `severity` (`OBS-GOV-01`)
- **Location:** `AutoValue_v2/05_backend/review_schemas.py` (`HumanReviewDecision`, lines 99–146)
- **Observed Behavior:** Sending `POST /api/appraisals/sessions/{id}/review` with `action="CONFIRMED"` and no `severity` returned HTTP `200` (`GOV-05`), because `HumanReviewDecision.severity` defaults to `None` unless `CONFIRMED` explicitly supplies one (`MODIFIED` requires `modified_damage_class` or `severity`, and `REJECTED` requires `audit_reason`). Documented as an intentional Phase 7B design behavior; downstream strict Tier 3 governance still safely withholds unverified catalog pricing (`"Repair estimate unavailable"`).
