"""Cross-tier governance gatekeeper preventing unreviewed defects from downstream use."""

from __future__ import annotations

from datetime import datetime, timezone

try:
    from .damage_schemas import (
        DamageDetectionBatch,
        DetectionReviewStatus,
        DetectionRunStatus,
    )
    from .human_review_service import HumanReviewService
    from .review_exceptions import (
        GovernanceViolationError,
        UnreviewedDetectionsPendingError,
    )
    from .review_schemas import (
        AssessmentStateEnum,
        DefectSeverityEnum,
        DefectSourceEnum,
        GovernanceAuditLog,
        HumanReviewDecision,
        HumanReviewResult,
        HumanReviewStatusEnum,
        PricingBaselineSnapshot,
        ReviewActionEnum,
        compute_pricing_features_sha256,
        compute_pricing_response_sha256,
        verify_pricing_log_consistency,
    )
    from .schemas import PricingResponse
except ImportError:
    from damage_schemas import (
        DamageDetectionBatch,
        DetectionReviewStatus,
        DetectionRunStatus,
    )
    from human_review_service import HumanReviewService
    from review_exceptions import (
        GovernanceViolationError,
        UnreviewedDetectionsPendingError,
    )
    from review_schemas import (
        AssessmentStateEnum,
        DefectSeverityEnum,
        DefectSourceEnum,
        GovernanceAuditLog,
        HumanReviewDecision,
        HumanReviewResult,
        HumanReviewStatusEnum,
        PricingBaselineSnapshot,
        ReviewActionEnum,
        compute_pricing_features_sha256,
        compute_pricing_response_sha256,
        verify_pricing_log_consistency,
    )
    from schemas import PricingResponse


class GovernanceService:
    """
    Validates cross-tier governance invariants and service-held custody
    between Tier 1 pricing, Tier 2 YOLO perception, and human review decisions.
    """

    def __init__(self, review_service: HumanReviewService | None = None) -> None:
        self._review_service = review_service

    def audit_review_gate(
        self,
        pricing_response: PricingResponse,
        detection_batch: DamageDetectionBatch | None,
        review_result: HumanReviewResult,
        perception_available: bool = True,
        pricing_baseline: PricingBaselineSnapshot | None = None,
        baseline_price_before_review: float | None = None,
        review_service: HumanReviewService | None = None,
    ) -> GovernanceAuditLog:
        """
        Audit all Phase 7B governance laws and emit an immutable GovernanceAuditLog.
        Verifies trusted session and baseline custody against HumanReviewService
        so fabricated, altered, or stale HumanReviewResult payloads are rejected.
        Does not mutate any input models.
        """
        checks_passed: list[str] = []
        violations: list[str] = []

        # 0. Service-held lifecycle & result custody verification
        custody_service = review_service if review_service is not None else self._review_service
        custody_baseline: PricingBaselineSnapshot | None = None
        if custody_service is None or not isinstance(custody_service, HumanReviewService):
            custody_ok = False
            violations.append(
                "Missing trusted HumanReviewService custody reference; "
                "session and baseline provenance cannot be verified."
            )
        else:
            custody_ok, custody_errors, custody_baseline = custody_service.verify_custody_state(
                review_result=review_result,
                detection_batch=detection_batch,
            )
            violations.extend(custody_errors)

        if custody_ok:
            checks_passed.append("TRUSTED_LIFECYCLE_CUSTODY_VERIFIED")

        # 1. Tier 1 base price invariance, baseline proof & log-price consistency
        base_price_ok = True
        if not isinstance(pricing_response, PricingResponse):
            base_price_ok = False
            violations.append("Invalid Tier 1 pricing_response object type.")
        else:
            if pricing_response.predicted_base_price <= 0:
                base_price_ok = False
                violations.append("Tier 1 predicted_base_price must be strictly positive.")
            if pricing_response.currency != "INR":
                base_price_ok = False
                violations.append("Tier 1 pricing currency must be INR.")
            if (
                pricing_response.confidence_interval_lower_bound is not None
                or pricing_response.confidence_interval_upper_bound is not None
                or pricing_response.confidence_interval_status
                != "PENDING_EMPIRICAL_CALIBRATION"
            ):
                base_price_ok = False
                violations.append(
                    "Tier 1 confidence interval governance status violation."
                )

            log_ok, allowed_tol = verify_pricing_log_consistency(
                pricing_response.predicted_base_price,
                pricing_response.log_prediction,
            )
            if not log_ok:
                base_price_ok = False
                violations.append(
                    "Tier 1 pricing log_prediction is inconsistent with predicted_base_price "
                    f"(allowed tolerance ₹ {allowed_tol:.4f})."
                )

            # Resolve authoritative sealed baseline from service-held custody
            session_baseline = custody_baseline
            if not custody_ok:
                base_price_ok = False
            if detection_batch is not None and session_baseline is None:
                base_price_ok = False
                violations.append(
                    "Trusted pre-perception PricingBaselineSnapshot is missing in "
                    "service custody when detection_batch is present."
                )
            if pricing_baseline is not None and session_baseline is not None:
                if pricing_baseline != session_baseline:
                    base_price_ok = False
                    violations.append(
                        "Explicit pricing_baseline disagrees with custody-bound pricing_baseline."
                    )

            active_baseline = session_baseline
            if active_baseline is None:
                base_price_ok = False
                if detection_batch is None:
                    violations.append(
                        "Missing trustworthy PricingBaselineSnapshot in service custody; "
                        "pricing invariance cannot be established."
                    )
            elif not isinstance(active_baseline, PricingBaselineSnapshot):
                base_price_ok = False
                violations.append("Invalid pricing_baseline type.")
            else:
                baseline_log_ok, baseline_tol = verify_pricing_log_consistency(
                    active_baseline.predicted_base_price,
                    active_baseline.log_prediction,
                )
                if not baseline_log_ok:
                    base_price_ok = False
                    violations.append(
                        "Captured pricing_baseline log_prediction is inconsistent with "
                        f"predicted_base_price (allowed tolerance ₹ {baseline_tol:.4f})."
                    )
                if pricing_response.predicted_base_price != active_baseline.predicted_base_price:
                    base_price_ok = False
                    violations.append(
                        "Base price invariance violated: predicted_base_price changed "
                        f"from baseline ₹ {active_baseline.predicted_base_price:,.2f} "
                        f"to ₹ {pricing_response.predicted_base_price:,.2f}."
                    )
                if pricing_response.log_prediction != active_baseline.log_prediction:
                    base_price_ok = False
                    violations.append(
                        "Base price invariance violated: log_prediction changed relative to baseline."
                    )
                if (
                    compute_pricing_features_sha256(pricing_response.features_used)
                    != active_baseline.features_sha256
                ):
                    base_price_ok = False
                    violations.append(
                        "Base price invariance violated: Tier 1 features_used changed relative to baseline."
                    )
                if (
                    compute_pricing_response_sha256(pricing_response)
                    != active_baseline.response_sha256
                ):
                    base_price_ok = False
                    violations.append(
                        "Base price invariance violated: PricingResponse digest does not match pre-review baseline."
                    )

            if (
                baseline_price_before_review is not None
                and pricing_response.predicted_base_price != baseline_price_before_review
            ):
                base_price_ok = False
                violations.append(
                    "Base price invariance violated: predicted_base_price differs from baseline_price_before_review."
                )

        if base_price_ok:
            checks_passed.append("TIER1_BASE_PRICE_INVARIANCE_VERIFIED")

        # 2. Detection batch snapshot & immutability checks
        detections = (
            tuple(detection_batch.detections) if detection_batch is not None else ()
        )
        detections_by_id = {det.detection_id: det for det in detections}
        batch_ok = True

        if not perception_available and detections:
            batch_ok = False
            violations.append(
                "Unavailable perception cannot carry candidate detections."
            )
        if detection_batch is None and review_result.raw_detections_count != 0:
            batch_ok = False
            violations.append(
                "Review result reports detections without a detection_batch."
            )
        if detection_batch is not None:
            if len(detections) != review_result.raw_detections_count:
                batch_ok = False
                violations.append(
                    f"Detection count mismatch: batch has {len(detections)}, "
                    f"review_result reports {review_result.raw_detections_count}."
                )
            if (
                detection_batch.status is DetectionRunStatus.ZERO_DETECTIONS_LOGGED
                and detections
            ):
                batch_ok = False
                violations.append(
                    "ZERO_DETECTIONS_LOGGED batch cannot contain candidate detections."
                )
            for det in detections:
                if det.review_status is not DetectionReviewStatus.PENDING_REVIEW:
                    batch_ok = False
                    violations.append(
                        f"Original detection '{det.detection_id}' snapshot is not PENDING_REVIEW."
                    )
        if batch_ok:
            checks_passed.append("ORIGINAL_DETECTIONS_PRESERVED_IMMUTABLE")

        # 3. Pending detections & review completion gate
        decisions_by_id: dict[str, HumanReviewDecision] = {
            dec.detection_id: dec for dec in review_result.decisions_applied
        }
        missing_decisions = [
            det_id for det_id in detections_by_id if det_id not in decisions_by_id
        ]

        pending_gate_ok = True
        if (
            review_result.pending_review_count > 0
            or review_result.pending_detection_ids
            or missing_decisions
        ):
            pending_gate_ok = False
            violations.append(
                "Unreviewed candidate detections remain pending; downstream progression is blocked."
            )
        if review_result.review_status is not HumanReviewStatusEnum.REVIEW_COMPLETED:
            pending_gate_ok = False
            violations.append(
                f"Review status is '{review_result.review_status.value}'; "
                "REVIEW_COMPLETED is required before downstream appraisal."
            )
        if pending_gate_ok:
            checks_passed.append("ALL_CANDIDATES_EXPLICITLY_REVIEWED")

        # 4. Zero-detection / undamaged safeguard
        zero_det_ok = True
        if (
            review_result.raw_detections_count == 0
            and not review_result.confirmed_defects
            and not review_result.undamaged_confirmed
        ):
            zero_det_ok = False
            if review_result.assessment_state is AssessmentStateEnum.ZERO_DETECTIONS_LOGGED:
                violations.append(
                    "Zero detections do not establish an undamaged vehicle; "
                    "explicit human undamaged confirmation or manual defect entry is required."
                )
            else:
                violations.append(
                    f"State '{review_result.assessment_state.value}' with zero defects "
                    "requires explicit human undamaged confirmation."
                )
        if review_result.confirmed_defects and review_result.undamaged_confirmed:
            zero_det_ok = False
            violations.append(
                "Contradictory state: undamaged_confirmed=True with confirmed defects present."
            )
        if zero_det_ok:
            checks_passed.append("ZERO_DETECTION_SAFEGUARD_VERIFIED")

        # 5. Confirmed defect & decision provenance audit
        provenance_ok = True
        yolo_count = 0
        manual_count = 0
        seen_yolo_refs: set[str] = set()

        for defect in review_result.confirmed_defects:
            if defect.source is DefectSourceEnum.YOLO_CONFIRMED:
                yolo_count += 1
                ref = defect.detection_reference
                if not ref or ref not in detections_by_id:
                    provenance_ok = False
                    violations.append(
                        f"YOLO confirmed defect '{defect.defect_id}' references unknown detection '{ref}'."
                    )
                    continue
                if ref in seen_yolo_refs:
                    provenance_ok = False
                    violations.append(
                        f"Duplicate confirmed defects reference detection '{ref}'."
                    )
                    continue
                seen_yolo_refs.add(ref)

                dec = decisions_by_id.get(ref)
                if dec is None or dec.action not in (
                    ReviewActionEnum.CONFIRMED,
                    ReviewActionEnum.MODIFIED,
                ):
                    provenance_ok = False
                    violations.append(
                        f"Defect '{defect.defect_id}' references detection '{ref}' "
                        "which was not explicitly CONFIRMED or MODIFIED."
                    )
                    continue

                orig = detections_by_id[ref]
                expected_class = (
                    dec.modified_damage_class
                    if (
                        dec.action is ReviewActionEnum.MODIFIED
                        and dec.modified_damage_class is not None
                    )
                    else orig.damage_class
                )
                expected_severity = dec.severity or DefectSeverityEnum.MINOR

                if defect.damage_class != expected_class:
                    provenance_ok = False
                    violations.append(
                        f"Confirmed defect '{defect.defect_id}' class '{defect.damage_class.value}' "
                        f"does not match reviewed class '{expected_class.value}'."
                    )
                if defect.severity != expected_severity:
                    provenance_ok = False
                    violations.append(
                        f"Confirmed defect '{defect.defect_id}' severity '{defect.severity.value}' "
                        f"does not match audited severity '{expected_severity.value}'."
                    )
                if defect.image_id != orig.image_id:
                    provenance_ok = False
                    violations.append(
                        f"Confirmed defect '{defect.defect_id}' image_id '{defect.image_id}' "
                        f"does not match original detection image_id '{orig.image_id}'."
                    )
                if defect.vehicle_view != orig.vehicle_view:
                    provenance_ok = False
                    violations.append(
                        f"Confirmed defect '{defect.defect_id}' vehicle_view '{defect.vehicle_view.value}' "
                        f"does not match original detection vehicle_view '{orig.vehicle_view.value}'."
                    )
            elif defect.source is DefectSourceEnum.HUMAN_MANUAL_ENTRY:
                manual_count += 1
                if defect.detection_reference is not None:
                    provenance_ok = False
                    violations.append(
                        f"Manual defect '{defect.defect_id}' must not carry detection_reference."
                    )

        expected_active_yolo = sum(
            1
            for dec in decisions_by_id.values()
            if dec.action in (ReviewActionEnum.CONFIRMED, ReviewActionEnum.MODIFIED)
        )
        expected_rejected = sum(
            1
            for dec in decisions_by_id.values()
            if dec.action is ReviewActionEnum.REJECTED
        )
        if yolo_count != review_result.confirmed_yolo_defects_count or yolo_count != expected_active_yolo:
            provenance_ok = False
            violations.append("YOLO confirmed defect count does not match applied decisions.")
        if manual_count != review_result.manual_defects_count:
            provenance_ok = False
            violations.append("Manual defect count mismatch.")
        if expected_rejected != review_result.rejected_detections_count:
            provenance_ok = False
            violations.append("Rejected detection count mismatch.")

        if provenance_ok:
            checks_passed.append("CONFIRMED_DEFECT_PROVENANCE_VERIFIED")

        governance_compliant = len(violations) == 0
        ready_for_downstream = governance_compliant

        formatted_entries = tuple(
            f"[{entry.timestamp.isoformat()}] {entry.event_type} ({entry.actor}): {entry.details}"
            for entry in review_result.audit_history
        ) + (
            f"[{datetime.now(timezone.utc).isoformat()}] GOVERNANCE_AUDIT: "
            f"compliant={governance_compliant}, ready={ready_for_downstream}, "
            f"confirmed_defects={len(review_result.confirmed_defects)}, "
            f"pending={review_result.pending_review_count}.",
        )

        safe_base_price = (
            pricing_response.predicted_base_price
            if isinstance(pricing_response, PricingResponse)
            and pricing_response.predicted_base_price > 0
            else 1.0
        )

        return GovernanceAuditLog(
            session_id=review_result.session_id,
            audited_at=datetime.now(timezone.utc),
            review_status=review_result.review_status,
            assessment_state=review_result.assessment_state,
            governance_compliant=governance_compliant,
            ready_for_downstream_appraisal=ready_for_downstream,
            base_price_inr=safe_base_price,
            base_price_invariant_verified=base_price_ok,
            pending_review_count=review_result.pending_review_count,
            confirmed_defects_count=len(review_result.confirmed_defects),
            checks_passed=tuple(checks_passed),
            violations=tuple(violations),
            audit_entries=formatted_entries,
        )

    def assert_ready_for_downstream_appraisal(
        self,
        pricing_response: PricingResponse,
        detection_batch: DamageDetectionBatch | None,
        review_result: HumanReviewResult,
        perception_available: bool = True,
        pricing_baseline: PricingBaselineSnapshot | None = None,
        baseline_price_before_review: float | None = None,
        review_service: HumanReviewService | None = None,
    ) -> GovernanceAuditLog:
        """
        Verify downstream readiness, raising an explicit governance exception
        if unreviewed candidates or policy violations are present.
        """
        audit_log = self.audit_review_gate(
            pricing_response=pricing_response,
            detection_batch=detection_batch,
            review_result=review_result,
            perception_available=perception_available,
            pricing_baseline=pricing_baseline,
            baseline_price_before_review=baseline_price_before_review,
            review_service=review_service,
        )
        if not audit_log.governance_compliant:
            if (
                review_result.pending_review_count > 0
                or review_result.pending_detection_ids
            ):
                raise UnreviewedDetectionsPendingError(
                    "; ".join(audit_log.violations)
                )
            raise GovernanceViolationError("; ".join(audit_log.violations))
        return audit_log
