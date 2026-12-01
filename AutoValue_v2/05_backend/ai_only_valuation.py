"""Validation, overlap deduplication, and provisional price calculation for AI_ONLY_DEMO."""

from __future__ import annotations

import math
from collections.abc import Sequence

try:
    from .ai_only_schemas import (
        AiDamageAssessmentItem,
        AiProvisionalValuation,
    )
except ImportError:
    from ai_only_schemas import (
        AiDamageAssessmentItem,
        AiProvisionalValuation,
    )


OVERLAP_IOU_THRESHOLD = 0.65
_PROVISIONAL_DISCLAIMER = (
    "AI_ESTIMATED_PROVISIONAL: Repair costs and deductions are AI-estimated from "
    "visible damage cues only. They do not represent certified workshop repair "
    "quotations, do not detect hidden structural/mechanical damage, and are not a "
    "guaranteed resale market price. Unverified workshop catalog values are excluded."
)


def compute_bbox_iou(
    box_a: tuple[float, float, float, float],
    box_b: tuple[float, float, float, float],
) -> float:
    """Compute normalized 2D Intersection-over-Union between two xyxy bounding boxes."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)
    if inter_x2 <= inter_x1 or inter_y2 <= inter_y1:
        return 0.0
    inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter_area
    if union <= 0.0:
        return 0.0
    return inter_area / union


def deduplicate_assessments(
    assessments: Sequence[AiDamageAssessmentItem],
    iou_threshold: float = OVERLAP_IOU_THRESHOLD,
) -> tuple[tuple[AiDamageAssessmentItem, ...], tuple[str, ...]]:
    """
    Suppress duplicate deductions when explicit duplicate links exist or when two
    detections on the same image_id and damage_category overlap above iou_threshold.
    Raw detection records remain untouched; only deduction accounting is deduplicated.
    """
    if not assessments:
        return (), ()

    notes: list[str] = []
    # Sort descending by suggested deduction so the primary instance retains deduction
    ordered_indices = sorted(
        range(len(assessments)),
        key=lambda idx: (-assessments[idx].suggested_deduction, idx),
    )

    accepted_primaries: list[AiDamageAssessmentItem] = []
    resolved_by_orig_idx: dict[int, AiDamageAssessmentItem] = {}
    seen_ids: set[str] = set()

    for idx in ordered_indices:
        item = assessments[idx]
        dup_parent: str | None = item.duplicate_of_damage_id

        if item.damage_id in seen_ids and dup_parent is None:
            dup_parent = item.damage_id

        if dup_parent is None:
            for primary in accepted_primaries:
                same_image = (
                    item.source_image_id is not None
                    and primary.source_image_id == item.source_image_id
                )
                same_class = item.damage_category is primary.damage_category
                if (
                    same_image
                    and same_class
                    and item.bbox_xyxy is not None
                    and primary.bbox_xyxy is not None
                    and compute_bbox_iou(item.bbox_xyxy, primary.bbox_xyxy) >= iou_threshold
                ):
                    dup_parent = primary.damage_id
                    break

        is_dup = bool(item.is_duplicate or dup_parent is not None)
        counted = not is_dup
        applied = round(float(item.suggested_deduction), 2) if counted else 0.0

        updated = item.model_copy(
            update={
                "is_duplicate": is_dup,
                "duplicate_of_damage_id": dup_parent if is_dup else None,
                "deduction_counted": counted,
                "applied_deduction": applied,
            }
        )
        if is_dup:
            notes.append(
                f"Duplicate/overlapping damage deduction suppressed for '{item.damage_id}' "
                f"(linked to '{dup_parent or 'primary'}')."
            )
        else:
            seen_ids.add(item.damage_id)
            accepted_primaries.append(updated)

        resolved_by_orig_idx[idx] = updated

    reordered = tuple(resolved_by_orig_idx[i] for i in range(len(assessments)))
    return reordered, tuple(notes)


def calculate_provisional_valuation(
    predicted_base_price_inr: float,
    assessments: Sequence[AiDamageAssessmentItem],
) -> tuple[tuple[AiDamageAssessmentItem, ...], AiProvisionalValuation]:
    """
    Validate all AI damage deductions, suppress duplicates, enforce base-price
    bounds (provisional_adjusted_value = max(0, predicted_base_price - total_deduction)),
    and emit an AI_ESTIMATED_PROVISIONAL summary without touching workshop catalog costs.
    """
    if (
        not isinstance(predicted_base_price_inr, (int, float))
        or isinstance(predicted_base_price_inr, bool)
        or not math.isfinite(predicted_base_price_inr)
        or predicted_base_price_inr <= 0.0
    ):
        raise ValueError(
            "predicted_base_price_inr must be a strictly positive finite INR value."
        )

    base_price = round(float(predicted_base_price_inr), 2)
    notes: list[str] = []

    for item in assessments:
        for val_name, val in (
            ("estimated_repair_cost_min", item.estimated_repair_cost_min),
            ("estimated_repair_cost_max", item.estimated_repair_cost_max),
            ("suggested_deduction", item.suggested_deduction),
        ):
            if not math.isfinite(val) or val < 0.0:
                raise ValueError(
                    f"Invalid {val_name} for damage '{item.damage_id}': {val!r}."
                )
        if item.estimated_repair_cost_max < item.estimated_repair_cost_min:
            raise ValueError(
                f"Repair cost max < min for damage '{item.damage_id}'."
            )

    deduped, dedup_notes = deduplicate_assessments(assessments)
    notes.extend(dedup_notes)

    counted_items = [item for item in deduped if item.deduction_counted]
    total_deduction_raw = sum(item.applied_deduction for item in counted_items)
    total_repair_min = round(sum(item.estimated_repair_cost_min for item in counted_items), 2)
    total_repair_max = round(sum(item.estimated_repair_cost_max for item in counted_items), 2)
    total_deduction = round(total_deduction_raw, 2)

    capped = total_deduction > base_price
    if capped:
        notes.append(
            f"Total AI-estimated deduction (INR {total_deduction:,.2f}) exceeded CatBoost base "
            f"price (INR {base_price:,.2f}); provisional adjusted value floored at INR 0.00."
        )

    provisional_value = round(max(0.0, base_price - total_deduction), 2)

    if not counted_items:
        deduction_basis = "none"
        has_fallback = False
    else:
        sources = {item.assessment_source for item in counted_items}
        if sources == {"gemini_live"}:
            deduction_basis = "gemini_live"
            has_fallback = False
        elif sources == {"heuristic_fallback"}:
            deduction_basis = "heuristic_fallback"
            has_fallback = True
            notes.append(
                "Repair deductions above are deterministic heuristic fallback estimates "
                "(not live Gemini output and not empirical workshop catalog prices)."
            )
        else:
            deduction_basis = "mixed"
            has_fallback = "heuristic_fallback" in sources
            notes.append(
                "Mixed deduction basis: provisional total combines live Gemini assessments "
                "with deterministic heuristic fallback estimates for omitted candidate(s); "
                "heuristic values are non-empirical and not verified workshop repair costs."
            )

    valuation = AiProvisionalValuation(
        predicted_base_price_inr=base_price,
        total_ai_estimated_deduction_inr=total_deduction,
        provisional_adjusted_value_inr=provisional_value,
        total_repair_cost_min_inr=total_repair_min,
        total_repair_cost_max_inr=total_repair_max,
        deduction_count_applied=len(counted_items),
        duplicate_suppressed_count=len(deduped) - len(counted_items),
        excessive_deduction_capped=capped,
        deduction_basis=deduction_basis,
        has_fallback_heuristic_estimates=has_fallback,
        validation_notes=tuple(notes),
        disclaimer=_PROVISIONAL_DISCLAIMER,
    )
    return deduped, valuation
