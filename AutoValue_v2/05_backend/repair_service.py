"""Strict-governance Tier 3 repair estimation using the workshop reference catalog."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

try:
    from .appraisal_schemas import (
        IndicativeValuationRange,
        RepairEstimate,
        RepairEstimateStatusEnum,
        UnverifiedReferenceCostItem,
        UnverifiedReferenceCostSummary,
    )
    from .review_exceptions import (
        GovernanceViolationError,
        UnreviewedDetectionsPendingError,
    )
    from .review_schemas import (
        AssessmentStateEnum,
        ConfirmedDefect,
        GovernanceAuditLog,
        HumanReviewResult,
        HumanReviewStatusEnum,
    )
except ImportError:
    from appraisal_schemas import (
        IndicativeValuationRange,
        RepairEstimate,
        RepairEstimateStatusEnum,
        UnverifiedReferenceCostItem,
        UnverifiedReferenceCostSummary,
    )
    from review_exceptions import (
        GovernanceViolationError,
        UnreviewedDetectionsPendingError,
    )
    from review_schemas import (
        AssessmentStateEnum,
        ConfirmedDefect,
        GovernanceAuditLog,
        HumanReviewResult,
        HumanReviewStatusEnum,
    )

DEFAULT_REPAIR_CATALOG_PATH = (
    Path(__file__).resolve().parent.parent
    / "04_architecture_design"
    / "workshop_repair_catalog.json"
)


class RepairEstimationService:
    """
    Evaluates confirmed physical defects strictly under Zero-Fabrication governance.

    Policy:
    - Any UNVERIFIED_PLACEHOLDER or missing catalog combination yields
      status='Repair estimate unavailable' with None repair totals and None adjusted bounds.
    - Populated placeholder rates may appear solely in
      unverified_reference_costs ('Unverified Reference Costs — Informational Only')
      and never affect adjusted valuation.
    - Completed undamaged / all-rejected assessments yield a zero deduction.
    - NO_IMAGES_PROVIDED / PERCEPTION_UNAVAILABLE without manual defects marks Tier 3 SKIPPED.
    """

    def __init__(self, catalog_path: str | Path | None = None) -> None:
        self.catalog_path = Path(catalog_path) if catalog_path else DEFAULT_REPAIR_CATALOG_PATH
        self._catalog_version = "unavailable"
        self._catalog_verification_status = "CATALOG_UNAVAILABLE"
        self._entries: dict[tuple[str, str], dict[str, Any]] = {}
        self._catalog_load_error: str | None = None
        self._load_catalog()

    def _load_catalog(self) -> None:
        if not self.catalog_path.is_file():
            self._catalog_load_error = (
                f"Repair reference catalog not found at '{self.catalog_path}'."
            )
            return
        try:
            data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
            self._catalog_version = str(data.get("catalog_version", "unknown"))
            self._catalog_verification_status = str(
                data.get("verification_status", "UNVERIFIED")
            )
            entries: dict[tuple[str, str], dict[str, Any]] = {}
            for raw_entry in data.get("entries", []):
                cls_key = str(raw_entry["damage_class"]).strip().lower()
                sev_key = str(raw_entry["severity"]).strip().lower()
                entries[(cls_key, sev_key)] = raw_entry
            self._entries = entries
        except Exception as exc:
            self._catalog_load_error = f"Failed to load repair catalog: {exc}"
            self._entries = {}

    @staticmethod
    def _enforce_governance_preconditions(
        review_result: HumanReviewResult | None,
        governance_audit: GovernanceAuditLog | None,
    ) -> None:
        if review_result is not None:
            if (
                review_result.pending_review_count > 0
                or review_result.pending_detection_ids
                or review_result.review_status is not HumanReviewStatusEnum.REVIEW_COMPLETED
            ):
                raise UnreviewedDetectionsPendingError(
                    "Tier 3 repair estimation blocked: human review is not completed."
                )
        if governance_audit is not None and not governance_audit.governance_compliant:
            raise GovernanceViolationError(
                "Tier 3 repair estimation blocked: governance audit did not pass."
            )

    def calculate_repair_estimate(
        self,
        confirmed_defects: Sequence[ConfirmedDefect],
        assessment_state: AssessmentStateEnum,
        base_price_inr: float,
        review_result: HumanReviewResult | None = None,
        governance_audit: GovernanceAuditLog | None = None,
    ) -> tuple[RepairEstimate, IndicativeValuationRange]:
        """Compute strict-governance Tier 3 repair estimate and adjusted price bounds."""
        self._enforce_governance_preconditions(review_result, governance_audit)
        if base_price_inr <= 0:
            raise GovernanceViolationError("base_price_inr must be strictly positive.")

        defects = tuple(confirmed_defects)

        # Case 1: Uninspected / perception-unavailable with zero manual defects -> SKIPPED
        if not defects and assessment_state in (
            AssessmentStateEnum.NO_IMAGES_PROVIDED,
            AssessmentStateEnum.PERCEPTION_UNAVAILABLE,
        ):
            note = (
                "No vehicle images were inspected and no manual defects were logged; "
                "Tier 3 repair estimation is skipped rather than certifying an undamaged vehicle."
                if assessment_state is AssessmentStateEnum.NO_IMAGES_PROVIDED
                else "Visual perception was unavailable and no manual defects were logged; "
                "Tier 3 repair estimation is skipped rather than certifying an undamaged vehicle."
            )
            estimate = RepairEstimate(
                status=RepairEstimateStatusEnum.SKIPPED,
                total_repair_min=None,
                total_repair_max=None,
                provenance_note=note,
            )
            valuation = IndicativeValuationRange(
                base_price_inr=base_price_inr,
                min_adjusted_price_inr=None,
                max_adjusted_price_inr=None,
                repair_estimate_status=RepairEstimateStatusEnum.SKIPPED,
                rationale=note,
            )
            return estimate, valuation

        # Case 2: Explicitly confirmed undamaged (ZERO_DETECTIONS_LOGGED + undamaged_confirmed,
        # or ALL_DEFECTS_REJECTED)
        if not defects:
            if (
                assessment_state is AssessmentStateEnum.ZERO_DETECTIONS_LOGGED
                and review_result is not None
                and not review_result.undamaged_confirmed
            ):
                raise GovernanceViolationError(
                    "ZERO_DETECTIONS_LOGGED requires undamaged_confirmed=True before Tier 3."
                )
            note = (
                "All candidate detections were explicitly rejected; zero repair deduction applied."
                if assessment_state is AssessmentStateEnum.ALL_DEFECTS_REJECTED
                else "Appraiser confirmed vehicle undamaged; zero repair deduction applied."
            )
            estimate = RepairEstimate(
                status=RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED,
                total_repair_min=0.0,
                total_repair_max=0.0,
                provenance_note=note,
            )
            valuation = IndicativeValuationRange(
                base_price_inr=base_price_inr,
                min_adjusted_price_inr=base_price_inr,
                max_adjusted_price_inr=base_price_inr,
                repair_estimate_status=RepairEstimateStatusEnum.NO_DEFECTS_CONFIRMED,
                rationale=note,
            )
            return estimate, valuation

        # Case 3: Confirmed defects present -> STRICT GOVERNANCE MODE
        if self._catalog_load_error is not None:
            note = (
                f"Repair estimate unavailable: {self._catalog_load_error} "
                "Zero-Fabrication Mandate prohibits invented repair deductions."
            )
            return (
                RepairEstimate(
                    status=RepairEstimateStatusEnum.UNAVAILABLE,
                    total_repair_min=None,
                    total_repair_max=None,
                    provenance_note=note,
                ),
                IndicativeValuationRange(
                    base_price_inr=base_price_inr,
                    min_adjusted_price_inr=None,
                    max_adjusted_price_inr=None,
                    repair_estimate_status=RepairEstimateStatusEnum.UNAVAILABLE,
                    rationale=note,
                ),
            )

        ref_items: list[UnverifiedReferenceCostItem] = []
        missing_combos: list[str] = []
        for defect in defects:
            combo_key = (defect.damage_class.value, defect.severity.value)
            entry = self._entries.get(combo_key)
            if entry is None:
                missing_combos.append(f"{combo_key[0]}:{combo_key[1]}")
                continue
            labor_min = float(entry["labor_cost_min"])
            labor_max = float(entry["labor_cost_max"])
            parts_min = float(entry["parts_cost_min"])
            parts_max = float(entry["parts_cost_max"])
            ref_items.append(
                UnverifiedReferenceCostItem(
                    defect_id=defect.defect_id,
                    damage_class=defect.damage_class,
                    severity=defect.severity,
                    labor_cost_min=labor_min,
                    labor_cost_max=labor_max,
                    parts_cost_min=parts_min,
                    parts_cost_max=parts_max,
                    subtotal_min=labor_min + parts_min,
                    subtotal_max=labor_max + parts_max,
                    repair_method=str(entry.get("repair_method", "Reference placeholder")),
                    verification_status="UNVERIFIED_PLACEHOLDER",
                )
            )

        unique_missing = tuple(sorted(set(missing_combos)))
        ref_summary = UnverifiedReferenceCostSummary(
            catalog_version=self._catalog_version,
            catalog_verification_status=self._catalog_verification_status,
            items=tuple(ref_items),
            missing_combinations=unique_missing,
            disclaimer=(
                "Unverified Reference Costs — Informational Only: workshop_repair_catalog.json "
                "contains unverified placeholder estimates and missing combinations; these values "
                "are excluded from valuation deductions under strict Zero-Fabrication governance."
            ),
        )

        missing_detail = (
            f" Missing combinations: {', '.join(unique_missing)}."
            if unique_missing
            else ""
        )
        note = (
            "Strict Governance Mode: repair catalog entries are marked UNVERIFIED_PLACEHOLDER "
            f"or unpopulated.{missing_detail} Repair totals and adjusted price bounds remain None."
        )
        estimate = RepairEstimate(
            status=RepairEstimateStatusEnum.UNAVAILABLE,
            total_repair_min=None,
            total_repair_max=None,
            provenance_note=note,
            unverified_reference_costs=ref_summary,
        )
        valuation = IndicativeValuationRange(
            base_price_inr=base_price_inr,
            min_adjusted_price_inr=None,
            max_adjusted_price_inr=None,
            repair_estimate_status=RepairEstimateStatusEnum.UNAVAILABLE,
            rationale=note,
        )
        return estimate, valuation
