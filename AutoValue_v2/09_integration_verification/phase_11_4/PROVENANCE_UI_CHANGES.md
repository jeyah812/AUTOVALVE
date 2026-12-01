# Phase 11.4 — Frontend Provenance UI Changes (`PROVENANCE_UI_CHANGES.md`)

**Files Modified (Frontend Only):**
- [types.ts](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/api/types.ts)
- [AiDemoReportStep.tsx](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/06_frontend/src/components/appraisal/AiDemoReportStep.tsx)

---

## 1. TypeScript Contract Additions (`src/api/types.ts`)
Added strictly optional, backward-compatible provenance types without altering existing fields or backend API assumptions:
- `AiAssessmentSource = "gemini_live" | "heuristic_fallback"`
- `AiDeductionBasis = "none" | "gemini_live" | "heuristic_fallback" | "mixed"`
- Extended `AiDamageAssessmentItem` with `assessment_source?: AiAssessmentSource | string`
- Extended `AiProvisionalValuation` with `deduction_basis?: AiDeductionBasis | string` and `has_fallback_heuristic_estimates?: boolean`

---

## 2. Valuation & Breakdown Indicators (`src/components/appraisal/AiDemoReportStep.tsx`)

### A. Valuation-Level `deduction_basis` Metadata Helper (`getDeductionBasisMeta`)
Handles all 4 known enum values plus missing/unknown values safely:
- `gemini_live`: Emerald badge **`Live Gemini Assessment`**; notes provisional AI guidance (not verified workshop quotes).
- `heuristic_fallback`: Amber badge **`Deterministic Heuristic Fallback`**; states explicitly that deductions use deterministic heuristic fallback estimates rather than live Gemini output and are **NOT verified workshop repair costs**.
- `mixed`: Amber badge **`Mixed (Live Gemini + Heuristic Fallback)`**; explicitly states provisional total combines live Gemini assessments with deterministic heuristic fallback estimates for omitted candidate(s) and heuristic values are **non-empirical and NOT verified workshop repair costs**.
- `none`: Slate badge **`No Damage Deductions`** (`No damage deductions were applied to the CatBoost baseline.`).
- Missing / unrecognized `deduction_basis`: Safe neutral fallback **`Provenance: <value>`** / **`Provenance: unspecified`**; still warns if `has_fallback_heuristic_estimates === true`.

### B. UI Placement & Constraints Preserved
1. **Deduction Summary Card (`data-testid="deduction-basis-badge"`):** Renders compact `basisMeta.label` pill directly inside the `"2. Total AI Deductions"` card without altering any INR amount, math, or repair band.
2. **Assessment Breakdown Header:** Displays `basisMeta.label` pill alongside existing `GeminiStatusPill`.
3. **Explicit Non-Verified Heuristic Callout (`data-testid="heuristic-fallback-banner"`):** Rendered whenever `basisMeta.isFallbackInvolved` is `true` (`heuristic_fallback`, `mixed`, or `has_fallback_heuristic_estimates: true`).
4. **Per-Defect Source Pill (`AssessmentSourceBadge`):** Placed alongside severity/confidence badges for every item in `assessments`:
   - `gemini_live` -> **`Source: Live Gemini`**
   - `heuristic_fallback` -> **`Source: Heuristic Fallback (Not Verified)`**
   - Missing/unknown -> safe neutral **`Source: Unspecified`** / `Source: <value>` (never mislabeled as `gemini_live` or verified).
5. **Untouched Guarantees:** Existing `pv.validation_notes` (`Valuation Validation Notes`), `GeminiStatusPill`, `pv.disclaimer`, YOLO confidence values, and CatBoost/provisional calculations were left completely unchanged.
