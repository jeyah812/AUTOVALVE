# Phase 11.2 — Targeted Backend Corrections Applied (`FIXES_APPLIED.md`)

**Date:** 2026-11-29  
**Scope:** Strictly the four targeted backend corrections approved from the Phase 11.1 audit. Model weights, frozen governance rules, frontend source files, and GitHub `origin/main` were left untouched.

---

## 1. Cross-Batch Duplicate Validation & Cycle Rejection
- **Files Modified:**
  - [ai_only_gemini_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_gemini_service.py) (`_find_duplicate_cycle_ids`, `_parse_and_validate_assessments`, `_assess_chunk`, `assess_damage`)
- **Changes Made:**
  1. Added optional `all_detections: Optional[Sequence[DamageDetection]] = None` to `_parse_and_validate_assessments()` and `_assess_chunk()`, passed with the complete session `detections` list during `>6`-image chunked calls (`MAX_GEMINI_IMAGES_PER_CALL = 6`).
  2. Candidate `damage_id` matching continues validating strictly against `det_by_id` (current batch's YOLO detections), while `duplicate_of_damage_id` references now validate against `all_det_by_id` (complete detection collection across all batches).
  3. Added `_find_duplicate_cycle_ids()` cycle detector along `damage_id -> duplicate_of_damage_id` links:
     - Intra-batch cycles (e.g., `A -> B -> A`) fail chunk JSON validation (`parsed_valid=False`) and trigger deterministic heuristic fallback.
     - Cross-batch cycles (e.g., batch 1 `det-1 -> det-7` combined with batch 2 `det-7 -> det-1`) are detected after batch merging; affected detections are reverted to explicit `heuristic_fallback` items (`is_duplicate=False`) with structured warnings and `parsed_valid=False`, preventing mutually-suppressing ₹0 deductions.
  4. Fabricated, dangling, and self-referential `duplicate_of_damage_id` references remain rejected cleanly.

---

## 2. Mixed Fallback Explanation & Provenance
- **Files Modified:**
  - [ai_only_valuation.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_valuation.py#L195-L203)
  - [ai_only_gemini_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/ai_only_gemini_service.py) (`generate_final_explanation`)
- **Changes Made:**
  1. In `calculate_provisional_valuation()`, when `deduction_basis == "mixed"` (live Gemini items combined with deterministic heuristic backfill items), `validation_notes` now explicitly records that the provisional total combines live Gemini assessments with deterministic non-empirical heuristic estimates that are not verified workshop repair costs.
  2. In `generate_final_explanation()`:
     - Added `deduction_basis`, `has_fallback_heuristic_estimates`, and per-item `assessment_source` to the JSON narrative payload.
     - Updated fallback Markdown rendering to surface the `deduction_basis` label explicitly and tag every heuristic item cleanly with `source='heuristic_fallback'` and `*(deterministic heuristic estimate; non-verified)*`.

---

## 3. Governed Service Thread-Safety & Concurrency Protection
- **Files Modified:**
  - [human_review_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/human_review_service.py)
  - [appraisal_service.py](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/appraisal_service.py)
- **Changes Made:**
  1. Added `self._lock = threading.RLock()` inside `HumanReviewService`, protecting all reads and atomic multi-dict updates across `self._sessions` and `self._custody_ledger` (`_initialize_session`, `verify_custody_state`, `get_session`, `submit_review_decisions` -> `_submit_review_decisions_locked`).
  2. Added `self._lock = threading.RLock()` and per-session locks `self._session_locks: dict[str, threading.RLock]` inside `AppraisalService`:
     - Session registration and lookup synchronize cleanly under `self._lock`.
     - Per-session operations (`get_session_state`, `get_uploaded_image`, `submit_review`, `finalize_appraisal`) synchronize under `_get_session_lock(session_id)`, allowing distinct sessions to execute concurrently while preventing intra-session race conditions between review updates, state reads, and governance finalization.
  3. Preserved every existing Phase 7B/8 custody, governance, and finalization rule verbatim.

---

## 4. Pinned Backend Dependency Manifest
- **Files Added / Updated:**
  - [requirements.txt](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/requirements.txt)
  - [README.md](file:///C:/Users/Harshini%20Darshan/OneDrive/Desktop/auto/AutoValue_v2/05_backend/README.md) (added `pip install -r AutoValue_v2/05_backend/requirements.txt`)
- **Changes Made:**
  - Pinned exact verified versions of the 18 direct runtime & test packages observed in the active Python `3.11.9` runtime while excluding legacy/unrelated workspace packages (`gradio`, `streamlit`) and separating out model binary setup.
