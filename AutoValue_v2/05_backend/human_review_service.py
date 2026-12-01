"""Human appraiser review session manager for Phase 7B damage governance."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import threading
from typing import Literal, Optional
from uuid import uuid4

from pydantic import ValidationError

try:
    from .damage_schemas import (
        DamageDetection,
        DamageDetectionBatch,
        DetectionRunStatus,
        UploadedImage,
    )
    from .damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from .review_exceptions import (
        GovernanceViolationError,
        InvalidReviewDecisionError,
        ReviewSessionNotFoundError,
        UnknownDetectionError,
        UnreviewedDetectionsPendingError,
    )
    from .review_schemas import (
        AssessmentStateEnum,
        AuditHistoryEntry,
        ConfirmedDefect,
        DefectSeverityEnum,
        DefectSourceEnum,
        DuplicateImageNotice,
        HumanReviewDecision,
        HumanReviewResult,
        HumanReviewSession,
        HumanReviewStatusEnum,
        PricingBaselineSnapshot,
        ReviewActionEnum,
        capture_pricing_baseline,
        compute_pricing_response_sha256,
        verify_pricing_log_consistency,
    )
    from .schemas import PricingResponse
except ImportError:
    from damage_schemas import (
        DamageDetection,
        DamageDetectionBatch,
        DetectionRunStatus,
        UploadedImage,
    )
    from damage_service import DEFAULT_CONFIDENCE_THRESHOLD, DamageDetectionService
    from review_exceptions import (
        GovernanceViolationError,
        InvalidReviewDecisionError,
        ReviewSessionNotFoundError,
        UnknownDetectionError,
        UnreviewedDetectionsPendingError,
    )
    from review_schemas import (
        AssessmentStateEnum,
        AuditHistoryEntry,
        ConfirmedDefect,
        DefectSeverityEnum,
        DefectSourceEnum,
        DuplicateImageNotice,
        HumanReviewDecision,
        HumanReviewResult,
        HumanReviewSession,
        HumanReviewStatusEnum,
        PricingBaselineSnapshot,
        ReviewActionEnum,
        capture_pricing_baseline,
        compute_pricing_response_sha256,
        verify_pricing_log_consistency,
    )
    from schemas import PricingResponse


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _detect_duplicate_images(
    images: Sequence[UploadedImage],
) -> tuple[DuplicateImageNotice, ...]:
    """Identify identical uploaded image payloads via SHA-256 without deleting views."""
    by_hash: OrderedDict[str, list[UploadedImage]] = OrderedDict()
    for image in images:
        by_hash.setdefault(image.sha256_hash, []).append(image)

    notices: list[DuplicateImageNotice] = []
    for sha256_hash, group in by_hash.items():
        if len(group) < 2:
            continue
        primary = group[0]
        duplicates = group[1:]
        dup_views = tuple(item.vehicle_view for item in duplicates)
        dup_ids = tuple(item.image_id for item in duplicates)
        view_list = ", ".join(v.value for v in (primary.vehicle_view, *dup_views))
        notices.append(
            DuplicateImageNotice(
                sha256_hash=sha256_hash,
                primary_image_id=primary.image_id,
                primary_vehicle_view=primary.vehicle_view,
                duplicate_image_ids=dup_ids,
                duplicate_vehicle_views=dup_views,
                message=(
                    f"Exact duplicate image payload (SHA-256 {sha256_hash[:12]}...) "
                    f"uploaded across views [{view_list}]; original image records preserved."
                ),
            )
        )
    return tuple(notices)


@dataclass(frozen=True)
class _SessionCustodyRecord:
    """Authoritative in-process custody record owned by HumanReviewService."""

    session_id: str
    lifecycle_origin: Literal["ORDERED_PERCEPTION", "NO_PERCEPTION"]
    pricing_baseline: Optional[PricingBaselineSnapshot]
    detection_batch: Optional[DamageDetectionBatch]
    revision: int
    current_result: Optional[HumanReviewResult] = None


class HumanReviewService:
    """
    Manages in-process human review sessions and custody state for Phase 7B.

    Invariants:
    - Perception-backed sessions can only be created via create_session_with_perception(),
      which seals PricingBaselineSnapshot before calling DamageDetectionService.
    - External detection_batch arguments in create_session() are rejected.
    - Original DamageDetection records remain immutable snapshots.
    - Unreviewed detections stay PENDING_REVIEW and are never auto-rejected or auto-approved.
    - Cross-view 2D detections are never automatically deduplicated.
    - Duplicate uploaded image bytes (SHA-256) emit non-destructive warnings.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, HumanReviewSession] = {}
        self._custody_ledger: dict[str, _SessionCustodyRecord] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _resolve_pricing_baseline(
        pricing_response: PricingResponse | None,
        pricing_baseline: PricingBaselineSnapshot | None,
        allow_raw_capture: bool,
    ) -> PricingBaselineSnapshot | None:
        """Validate a sealed PricingBaselineSnapshot or capture one only when permitted."""
        if pricing_baseline is not None:
            if not isinstance(pricing_baseline, PricingBaselineSnapshot):
                raise InvalidReviewDecisionError(
                    "pricing_baseline must be a PricingBaselineSnapshot."
                )
            ok_log, _ = verify_pricing_log_consistency(
                pricing_baseline.predicted_base_price,
                pricing_baseline.log_prediction,
            )
            if not ok_log:
                raise InvalidReviewDecisionError(
                    "Supplied pricing_baseline fails log_prediction consistency."
                )
            if pricing_response is not None:
                if (
                    compute_pricing_response_sha256(pricing_response)
                    != pricing_baseline.response_sha256
                ):
                    raise GovernanceViolationError(
                        "pricing_response does not match supplied pre-perception pricing_baseline."
                    )
            return pricing_baseline

        if not allow_raw_capture:
            raise GovernanceViolationError(
                "A PricingResponse or pre-perception baseline is required."
            )

        if pricing_response is not None:
            try:
                return capture_pricing_baseline(pricing_response)
            except ValueError as exc:
                raise InvalidReviewDecisionError(
                    f"Failed to capture pre-review pricing baseline: {exc}"
                ) from exc
        return None

    def _initialize_session(
        self,
        detection_batch: DamageDetectionBatch | None,
        images: Sequence[UploadedImage],
        perception_available: bool,
        actor: str,
        captured_baseline: PricingBaselineSnapshot | None,
        lifecycle_origin: Literal["ORDERED_PERCEPTION", "NO_PERCEPTION"],
    ) -> HumanReviewSession:
        """Create and register session state plus service-held custody."""
        if not perception_available and detection_batch is not None and detection_batch.detections:
            raise InvalidReviewDecisionError(
                "Unavailable perception cannot supply candidate detections."
            )

        detections: tuple[DamageDetection, ...] = (
            tuple(detection_batch.detections) if detection_batch is not None else ()
        )
        seen_ids: set[str] = set()
        for det in detections:
            if det.detection_id in seen_ids:
                raise InvalidReviewDecisionError(
                    f"Duplicate detection_id '{det.detection_id}' in detection batch."
                )
            seen_ids.add(det.detection_id)

        uploaded_images = tuple(images)
        duplicate_notices = _detect_duplicate_images(uploaded_images)

        now = _utc_now()
        audit_entries: list[AuditHistoryEntry] = []

        if not perception_available:
            assessment_state = AssessmentStateEnum.PERCEPTION_UNAVAILABLE
        elif detection_batch is None or (
            detection_batch.status is DetectionRunStatus.NO_IMAGES_PROVIDED
        ):
            assessment_state = AssessmentStateEnum.NO_IMAGES_PROVIDED
        elif detection_batch.status is DetectionRunStatus.ZERO_DETECTIONS_LOGGED:
            assessment_state = AssessmentStateEnum.ZERO_DETECTIONS_LOGGED
        else:
            assessment_state = AssessmentStateEnum.DEFECTS_AWAITING_REVIEW

        pending_ids = tuple(det.detection_id for det in detections)
        session_id = str(uuid4())

        audit_entries.append(
            AuditHistoryEntry(
                timestamp=now,
                actor=actor,
                event_type="SESSION_CREATED",
                details=(
                    f"Session initialized with state={assessment_state.value}, "
                    f"lifecycle={lifecycle_origin}, "
                    f"candidates={len(pending_ids)}, images={len(uploaded_images)}."
                ),
            )
        )
        for notice in duplicate_notices:
            audit_entries.append(
                AuditHistoryEntry(
                    timestamp=now,
                    actor=actor,
                    event_type="DUPLICATE_IMAGE_WARNING",
                    details=notice.message,
                )
            )
        if captured_baseline is not None:
            audit_entries.append(
                AuditHistoryEntry(
                    timestamp=now,
                    actor=actor,
                    event_type="PRICING_BASELINE_CAPTURED",
                    details=(
                        f"Sealed Tier 1 baseline ₹ {captured_baseline.predicted_base_price:,.2f} "
                        f"(sha256={captured_baseline.response_sha256[:12]}...)."
                    ),
                )
            )

        session = HumanReviewSession(
            session_id=session_id,
            created_at=now,
            updated_at=now,
            perception_available=perception_available,
            pricing_baseline=captured_baseline,
            detection_batch=detection_batch,
            uploaded_images=uploaded_images,
            duplicate_image_notices=duplicate_notices,
            review_status=HumanReviewStatusEnum.PENDING_REVIEW,
            assessment_state=assessment_state,
            pending_detection_ids=pending_ids,
            audit_history=tuple(audit_entries),
        )
        with self._lock:
            self._sessions[session_id] = session
            self._custody_ledger[session_id] = _SessionCustodyRecord(
                session_id=session_id,
                lifecycle_origin=lifecycle_origin,
                pricing_baseline=captured_baseline,
                detection_batch=detection_batch,
                revision=0,
                current_result=None,
            )
        return session

    def create_session(
        self,
        detection_batch: DamageDetectionBatch | None = None,
        images: Sequence[UploadedImage] = (),
        perception_available: bool = True,
        actor: str = "system",
        pricing_response: PricingResponse | None = None,
        pricing_baseline: PricingBaselineSnapshot | None = None,
    ) -> HumanReviewSession:
        """
        Create a no-perception or manual-review session (detection_batch must be None).

        External DamageDetectionBatch objects are rejected here; perception-backed
        sessions must be created through create_session_with_perception() so that
        PricingBaselineSnapshot is sealed by the service before perception executes.
        """
        actor_clean = actor.strip() if isinstance(actor, str) else ""
        if not actor_clean:
            raise InvalidReviewDecisionError("Actor identifier cannot be empty.")

        if detection_batch is not None:
            raise GovernanceViolationError(
                "External detection_batch cannot be passed to create_session(); "
                "perception-backed sessions must use create_session_with_perception() "
                "so PricingBaselineSnapshot is captured before perception runs."
            )

        captured_baseline = self._resolve_pricing_baseline(
            pricing_response=pricing_response,
            pricing_baseline=pricing_baseline,
            allow_raw_capture=True,
        )
        return self._initialize_session(
            detection_batch=None,
            images=images,
            perception_available=perception_available,
            actor=actor_clean,
            captured_baseline=captured_baseline,
            lifecycle_origin="NO_PERCEPTION",
        )

    def create_session_with_perception(
        self,
        damage_service: DamageDetectionService | None = None,
        images: Sequence[UploadedImage] = (),
        pricing_response: PricingResponse | None = None,
        conf_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        perception_available: bool = True,
        actor: str = "system",
    ) -> HumanReviewSession:
        """
        Enforce the trusted perception-backed lifecycle:
        1. Seal PricingBaselineSnapshot from PricingResponse BEFORE perception begins.
        2. Invoke DamageDetectionService.detect_defects() when perception is available.
        3. Verify PricingResponse was not altered during perception.
        4. Initialize session and service-held custody carrying the baseline and batch.
        """
        actor_clean = actor.strip() if isinstance(actor, str) else ""
        if not actor_clean:
            raise InvalidReviewDecisionError("Actor identifier cannot be empty.")

        if not perception_available:
            sealed_baseline = self._resolve_pricing_baseline(
                pricing_response=pricing_response,
                pricing_baseline=None,
                allow_raw_capture=True,
            )
            return self._initialize_session(
                detection_batch=None,
                images=images,
                perception_available=False,
                actor=actor_clean,
                captured_baseline=sealed_baseline,
                lifecycle_origin="NO_PERCEPTION",
            )

        if not isinstance(damage_service, DamageDetectionService):
            raise InvalidReviewDecisionError(
                "damage_service must be a DamageDetectionService instance when perception_available=True."
            )
        if pricing_response is None:
            raise GovernanceViolationError(
                "A Tier 1 pricing_response is required before running perception so the "
                "trusted workflow can seal PricingBaselineSnapshot first."
            )

        try:
            sealed_baseline = capture_pricing_baseline(pricing_response)
        except ValueError as exc:
            raise InvalidReviewDecisionError(
                f"Failed to capture pre-perception pricing baseline: {exc}"
            ) from exc

        detection_batch = damage_service.detect_defects(
            images=images,
            conf_threshold=conf_threshold,
        )
        if (
            compute_pricing_response_sha256(pricing_response)
            != sealed_baseline.response_sha256
        ):
            raise GovernanceViolationError(
                "PricingResponse was altered during perception execution."
            )

        return self._initialize_session(
            detection_batch=detection_batch,
            images=images,
            perception_available=True,
            actor=actor_clean,
            captured_baseline=sealed_baseline,
            lifecycle_origin="ORDERED_PERCEPTION",
        )

    def verify_custody_state(
        self,
        review_result: HumanReviewResult,
        detection_batch: DamageDetectionBatch | None,
    ) -> tuple[bool, tuple[str, ...], Optional[PricingBaselineSnapshot]]:
        """
        Verify against service-held custody that review_result is the current
        result issued for a valid session and matches its captured baseline and batch.
        """
        if not isinstance(review_result, HumanReviewResult):
            return False, ("review_result must be a HumanReviewResult instance.",), None

        with self._lock:
            custody = self._custody_ledger.get(review_result.session_id)
        if custody is None:
            return (
                False,
                (
                    f"Untrusted review_result: session '{review_result.session_id}' "
                    "was not issued by this HumanReviewService.",
                ),
                None,
            )

        errors: list[str] = []
        if custody.current_result is None:
            errors.append(
                f"Untrusted review_result: session '{review_result.session_id}' "
                "has no service-issued review submission."
            )
        elif review_result is not custody.current_result:
            errors.append(
                f"Untrusted, copied, or stale review_result: instance does not match current "
                f"service-held custody object (revision={custody.revision}) for session '{review_result.session_id}'."
            )

        if custody.lifecycle_origin == "ORDERED_PERCEPTION":
            if custody.pricing_baseline is None:
                errors.append(
                    "Ordered perception session custody is missing sealed PricingBaselineSnapshot."
                )
            if detection_batch is None or detection_batch != custody.detection_batch:
                errors.append(
                    "Submitted detection_batch does not match service-held perception custody."
                )
        else:
            if detection_batch is not None:
                errors.append(
                    "NO_PERCEPTION session custody cannot carry an external detection_batch."
                )

        return len(errors) == 0, tuple(errors), custody.pricing_baseline

    def get_session(self, session_id: str) -> HumanReviewSession:
        """Retrieve an existing review session snapshot."""
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise ReviewSessionNotFoundError(
                f"Review session '{session_id}' was not found."
            )
        return session

    def get_pending_detections(self, session_id: str) -> tuple[DamageDetection, ...]:
        """Return candidate detections that still await human review."""
        session = self.get_session(session_id)
        if session.detection_batch is None:
            return ()
        pending_set = set(session.pending_detection_ids)
        return tuple(
            det
            for det in session.detection_batch.detections
            if det.detection_id in pending_set
        )

    def submit_review_decisions(
        self,
        session_id: str,
        decisions: Sequence[HumanReviewDecision] = (),
        manual_defects: Sequence[ConfirmedDefect] = (),
        confirm_undamaged: bool = False,
        reviewer_id: str = "appraiser_default",
    ) -> HumanReviewResult:
        """Apply explicit appraiser decisions, manual defects, or undamaged confirmation."""
        with self._lock:
            return self._submit_review_decisions_locked(
                session_id=session_id,
                decisions=decisions,
                manual_defects=manual_defects,
                confirm_undamaged=confirm_undamaged,
                reviewer_id=reviewer_id,
            )

    def _submit_review_decisions_locked(
        self,
        session_id: str,
        decisions: Sequence[HumanReviewDecision] = (),
        manual_defects: Sequence[ConfirmedDefect] = (),
        confirm_undamaged: bool = False,
        reviewer_id: str = "appraiser_default",
    ) -> HumanReviewResult:
        session = self.get_session(session_id)
        custody = self._custody_ledger.get(session_id)
        if custody is None:
            raise GovernanceViolationError(
                f"Review session '{session_id}' has no trusted service custody record."
            )
        if custody.lifecycle_origin == "ORDERED_PERCEPTION" and custody.pricing_baseline is None:
            raise GovernanceViolationError(
                "Perception-backed review session is missing a sealed "
                "pre-perception PricingBaselineSnapshot."
            )
        cleaned_reviewer = reviewer_id.strip() if isinstance(reviewer_id, str) else ""
        if not cleaned_reviewer:
            raise InvalidReviewDecisionError("reviewer_id cannot be empty.")

        orig_detections: tuple[DamageDetection, ...] = (
            tuple(session.detection_batch.detections)
            if session.detection_batch is not None
            else ()
        )
        detections_by_id = {det.detection_id: det for det in orig_detections}

        validated_decisions: list[HumanReviewDecision] = []
        batch_decision_ids: set[str] = set()
        for raw_decision in decisions:
            if isinstance(raw_decision, HumanReviewDecision):
                dec = raw_decision
            else:
                try:
                    dec = HumanReviewDecision.model_validate(raw_decision)
                except ValidationError as exc:
                    raise InvalidReviewDecisionError(
                        f"Invalid review decision: {exc}"
                    ) from exc

            if dec.detection_id not in detections_by_id:
                raise UnknownDetectionError(
                    f"Detection ID '{dec.detection_id}' does not belong to session '{session_id}'."
                )
            if dec.detection_id in batch_decision_ids:
                raise InvalidReviewDecisionError(
                    f"Duplicate decision for detection_id '{dec.detection_id}' in single submission."
                )
            batch_decision_ids.add(dec.detection_id)
            validated_decisions.append(dec)

        validated_manual: list[ConfirmedDefect] = []
        for raw_defect in manual_defects:
            if isinstance(raw_defect, ConfirmedDefect):
                defect = raw_defect
            else:
                try:
                    defect = ConfirmedDefect.model_validate(raw_defect)
                except ValidationError as exc:
                    raise InvalidReviewDecisionError(
                        f"Invalid manual defect payload: {exc}"
                    ) from exc

            if defect.source is not DefectSourceEnum.HUMAN_MANUAL_ENTRY:
                raise InvalidReviewDecisionError(
                    "Manual defects must have source='human_manual_entry'."
                )
            validated_manual.append(defect)

        latest_map: dict[str, HumanReviewDecision] = {
            dec.detection_id: dec for dec in session.latest_decisions
        }
        for dec in validated_decisions:
            latest_map[dec.detection_id] = dec

        existing_yolo_by_ref: dict[str, ConfirmedDefect] = {
            d.detection_reference: d
            for d in session.confirmed_yolo_defects
            if d.detection_reference is not None
        }
        prev_decision_by_id: dict[str, HumanReviewDecision] = {
            dec.detection_id: dec for dec in session.latest_decisions
        }

        new_pending_ids = tuple(
            det.detection_id
            for det in orig_detections
            if det.detection_id not in latest_map
        )
        new_rejected_ids = tuple(
            det.detection_id
            for det in orig_detections
            if det.detection_id in latest_map
            and latest_map[det.detection_id].action is ReviewActionEnum.REJECTED
        )

        new_confirmed_yolo: list[ConfirmedDefect] = []
        for det in orig_detections:
            dec = latest_map.get(det.detection_id)
            if dec is None or dec.action is ReviewActionEnum.REJECTED:
                continue
            prev_dec = prev_decision_by_id.get(det.detection_id)
            if prev_dec == dec and det.detection_id in existing_yolo_by_ref:
                new_confirmed_yolo.append(existing_yolo_by_ref[det.detection_id])
                continue

            resolved_class = (
                dec.modified_damage_class
                if (
                    dec.action is ReviewActionEnum.MODIFIED
                    and dec.modified_damage_class is not None
                )
                else det.damage_class
            )
            resolved_severity = dec.severity or DefectSeverityEnum.MINOR
            new_confirmed_yolo.append(
                ConfirmedDefect(
                    damage_class=resolved_class,
                    severity=resolved_severity,
                    source=DefectSourceEnum.YOLO_CONFIRMED,
                    detection_reference=det.detection_id,
                    image_id=det.image_id,
                    vehicle_view=det.vehicle_view,
                    confirmed_by=dec.reviewer_id,
                    confirmed_at=dec.reviewed_at,
                    notes=dec.audit_reason,
                )
            )

        all_manual_defects = session.manual_defects + tuple(validated_manual)
        all_confirmed_defects = tuple(new_confirmed_yolo) + all_manual_defects

        if confirm_undamaged:
            if new_pending_ids:
                raise UnreviewedDetectionsPendingError(
                    "Cannot confirm vehicle undamaged while candidate detections remain pending."
                )
            if all_confirmed_defects:
                raise InvalidReviewDecisionError(
                    "Cannot confirm vehicle undamaged when confirmed or manual defects exist."
                )

        now = _utc_now()
        new_audit_entries: list[AuditHistoryEntry] = list(session.audit_history)

        for dec in validated_decisions:
            orig = detections_by_id[dec.detection_id]
            if dec.action is ReviewActionEnum.CONFIRMED:
                sev = (dec.severity or DefectSeverityEnum.MINOR).value
                summary = f"Confirmed {orig.damage_class.value} (severity={sev})."
            elif dec.action is ReviewActionEnum.MODIFIED:
                cls_val = (dec.modified_damage_class or orig.damage_class).value
                sev = (dec.severity or DefectSeverityEnum.MINOR).value
                summary = (
                    f"Modified {orig.damage_class.value} -> {cls_val} (severity={sev})."
                )
            else:
                summary = f"Rejected {orig.damage_class.value}; reason='{dec.audit_reason}'."
            new_audit_entries.append(
                AuditHistoryEntry(
                    timestamp=dec.reviewed_at,
                    actor=dec.reviewer_id,
                    event_type=f"DECISION_{dec.action.value}",
                    details=summary,
                    detection_id=dec.detection_id,
                )
            )

        for defect in validated_manual:
            new_audit_entries.append(
                AuditHistoryEntry(
                    timestamp=defect.confirmed_at,
                    actor=defect.confirmed_by,
                    event_type="MANUAL_DEFECT_ADDED",
                    details=(
                        f"Added manual defect {defect.damage_class.value} "
                        f"(severity={defect.severity.value}, view={defect.vehicle_view.value})."
                    ),
                )
            )

        undamaged_confirmed = session.undamaged_confirmed
        undamaged_confirmed_by = session.undamaged_confirmed_by
        undamaged_confirmed_at = session.undamaged_confirmed_at

        if all_confirmed_defects and undamaged_confirmed:
            undamaged_confirmed = False
            undamaged_confirmed_by = None
            undamaged_confirmed_at = None
            new_audit_entries.append(
                AuditHistoryEntry(
                    timestamp=now,
                    actor=cleaned_reviewer,
                    event_type="UNDAMAGED_CONFIRMATION_SUPERSEDED",
                    details="Prior undamaged confirmation cleared due to newly confirmed defects.",
                )
            )
        elif confirm_undamaged:
            undamaged_confirmed = True
            undamaged_confirmed_by = cleaned_reviewer
            undamaged_confirmed_at = now
            new_audit_entries.append(
                AuditHistoryEntry(
                    timestamp=now,
                    actor=cleaned_reviewer,
                    event_type="UNDAMAGED_CONFIRMED",
                    details="Appraiser explicitly confirmed no defects present after review.",
                )
            )

        if new_pending_ids:
            review_status = (
                HumanReviewStatusEnum.REVIEW_IN_PROGRESS
                if (latest_map or all_manual_defects)
                else HumanReviewStatusEnum.PENDING_REVIEW
            )
            assessment_state = AssessmentStateEnum.DEFECTS_AWAITING_REVIEW
        elif all_confirmed_defects:
            review_status = HumanReviewStatusEnum.REVIEW_COMPLETED
            assessment_state = AssessmentStateEnum.DEFECTS_CONFIRMED
        elif orig_detections:
            review_status = HumanReviewStatusEnum.REVIEW_COMPLETED
            assessment_state = AssessmentStateEnum.ALL_DEFECTS_REJECTED
        else:
            if not session.perception_available:
                assessment_state = AssessmentStateEnum.PERCEPTION_UNAVAILABLE
            elif (
                session.detection_batch is None
                or session.detection_batch.status is DetectionRunStatus.NO_IMAGES_PROVIDED
            ):
                assessment_state = AssessmentStateEnum.NO_IMAGES_PROVIDED
            else:
                assessment_state = AssessmentStateEnum.ZERO_DETECTIONS_LOGGED

            review_status = (
                HumanReviewStatusEnum.REVIEW_COMPLETED
                if undamaged_confirmed
                else HumanReviewStatusEnum.PENDING_REVIEW
            )

        ordered_latest = tuple(
            latest_map[det.detection_id]
            for det in orig_detections
            if det.detection_id in latest_map
        )
        updated_history = session.decisions_history + tuple(validated_decisions)

        updated_session = HumanReviewSession(
            session_id=session.session_id,
            created_at=session.created_at,
            updated_at=now,
            perception_available=session.perception_available,
            pricing_baseline=session.pricing_baseline,
            detection_batch=session.detection_batch,
            uploaded_images=session.uploaded_images,
            duplicate_image_notices=session.duplicate_image_notices,
            review_status=review_status,
            assessment_state=assessment_state,
            pending_detection_ids=new_pending_ids,
            decisions_history=updated_history,
            latest_decisions=ordered_latest,
            confirmed_yolo_defects=tuple(new_confirmed_yolo),
            manual_defects=all_manual_defects,
            rejected_detection_ids=new_rejected_ids,
            undamaged_confirmed=undamaged_confirmed,
            undamaged_confirmed_by=undamaged_confirmed_by,
            undamaged_confirmed_at=undamaged_confirmed_at,
            audit_history=tuple(new_audit_entries),
        )
        self._sessions[session_id] = updated_session

        result = HumanReviewResult(
            session_id=updated_session.session_id,
            review_status=updated_session.review_status,
            assessment_state=updated_session.assessment_state,
            perception_available=updated_session.perception_available,
            pricing_baseline=custody.pricing_baseline,
            raw_detections_count=len(orig_detections),
            pending_review_count=len(updated_session.pending_detection_ids),
            pending_detection_ids=updated_session.pending_detection_ids,
            confirmed_yolo_defects_count=len(updated_session.confirmed_yolo_defects),
            rejected_detections_count=len(updated_session.rejected_detection_ids),
            manual_defects_count=len(updated_session.manual_defects),
            confirmed_defects=updated_session.confirmed_defects,
            decisions_applied=updated_session.latest_decisions,
            duplicate_image_notices=updated_session.duplicate_image_notices,
            undamaged_confirmed=updated_session.undamaged_confirmed,
            undamaged_confirmed_by=updated_session.undamaged_confirmed_by,
            undamaged_confirmed_at=updated_session.undamaged_confirmed_at,
            audit_history=updated_session.audit_history,
        )
        self._custody_ledger[session_id] = _SessionCustodyRecord(
            session_id=session_id,
            lifecycle_origin=custody.lifecycle_origin,
            pricing_baseline=custody.pricing_baseline,
            detection_batch=custody.detection_batch,
            revision=custody.revision + 1,
            current_result=result,
        )
        return result
