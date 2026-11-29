"""Gemini multimodal assessment and narrative service for AI_ONLY_DEMO."""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Sequence
from typing import Any, Optional

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

try:
    from .ai_only_schemas import (
        AiDamageAssessmentBatch,
        AiDamageAssessmentItem,
        AiGeminiCallStatus,
        AiNarrativeBlock,
        AiProvisionalValuation,
        AiSeverityEnum,
    )
    from .damage_schemas import (
        CarDDDamageClass,
        DamageDetection,
        DamageDetectionBatch,
        UploadedImage,
        VehicleView,
    )
    from .schemas import PricingResponse
except ImportError:
    from ai_only_schemas import (
        AiDamageAssessmentBatch,
        AiDamageAssessmentItem,
        AiGeminiCallStatus,
        AiNarrativeBlock,
        AiProvisionalValuation,
        AiSeverityEnum,
    )
    from damage_schemas import (
        CarDDDamageClass,
        DamageDetection,
        DamageDetectionBatch,
        UploadedImage,
        VehicleView,
    )
    from schemas import PricingResponse


DEFAULT_GEMINI_MODEL_ID = "gemini-3.8-flash"
FALLBACK_CANDIDATE_MODELS: tuple[str, ...] = (
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
)

_ASSESSMENT_SYSTEM_PROMPT = (
    "You are AutoValue India's automotive visual damage assessor for an AI-only demo workflow. "
    "Evaluate the supplied YOLO11s CarDD damage detections and uploaded vehicle photographs. "
    "STRICT RULES:\n"
    "1. Return ONLY a valid JSON object matching: {\"assessments\": [...], \"overall_uncertainty\": \"...\"}.\n"
    "2. Each element in \"assessments\" MUST include ALL exact keys:\n"
    "   - damage_id (string matching the candidate detection_id when derived from YOLO)\n"
    "   - damage_category (strictly one of: dent, scratch, crack, glass_shatter, lamp_broken, tire_flat)\n"
    "   - estimated_severity (strictly one of: minor, moderate, severe)\n"
    "   - visual_observations (non-empty string describing visible surface evidence)\n"
    "   - estimated_repair_cost_min (non-negative number in INR)\n"
    "   - estimated_repair_cost_max (non-negative number in INR >= min)\n"
    "   - suggested_deduction (non-negative number in INR; set 0 if duplicate of another item)\n"
    "   - uncertainty (non-empty string noting blurry/dark/unclear views or confidence limits)\n"
    "   - explanation (non-empty string explaining rationale; never claim hidden mechanical knowledge or certified workshop quotes)\n"
    "   - is_duplicate (boolean, optional)\n"
    "   - duplicate_of_damage_id (string or null, optional)\n"
    "3. NEVER invent defects if images are unclear; state uncertainty instead.\n"
    "4. If multiple overlapping detections describe the same physical damage, mark is_duplicate=true, "
    "set duplicate_of_damage_id to the primary damage_id, and set suggested_deduction=0.\n"
    "5. Repair cost estimates and deductions apply strictly to Indian used-car provisional demo guidance."
)

_PRELIM_SYSTEM_PROMPT = (
    "You are AutoValue India's appraisal assistant. Write a concise preliminary damage and "
    "valuation overview in Markdown BEFORE repair-cost modeling completes. State the immutable "
    "CatBoost INR base price and summarize the raw YOLO detections without inventing repair costs "
    "or pretending hidden damage is known."
)

_FINAL_SYSTEM_PROMPT = (
    "You are AutoValue India's appraisal report writer for AI_ONLY_DEMO. Explain ONLY the factual "
    "numbers provided in the JSON payload in clean Markdown sections:\n"
    "1. Executive Summary\n"
    "2. Original CatBoost Base Valuation (immutable)\n"
    "3. YOLO Damage Detections & Gemini Assessment\n"
    "4. Estimated Repair Cost Range & Applied Deduction\n"
    "5. Provisional Adjusted Value & Disclaimers\n"
    "STRICT RULES: Never recalculate or override any INR figure; clearly label the adjusted "
    "valuation as AI_ESTIMATED_PROVISIONAL and non-guaranteed, and never present unverified "
    "workshop catalog entries as certified quotes."
)

# Conservative deterministic fallback bands used ONLY when Gemini is unavailable/invalid
_FALLBACK_COST_GUIDE: dict[tuple[str, str], tuple[float, float, float]] = {
    ("dent", "minor"): (2500.0, 4500.0, 3500.0),
    ("dent", "moderate"): (5000.0, 9500.0, 7000.0),
    ("dent", "severe"): (10000.0, 22000.0, 15000.0),
    ("scratch", "minor"): (1500.0, 3500.0, 2500.0),
    ("scratch", "moderate"): (3500.0, 7500.0, 5000.0),
    ("scratch", "severe"): (7500.0, 15000.0, 10000.0),
    ("crack", "minor"): (3000.0, 6000.0, 4500.0),
    ("crack", "moderate"): (6000.0, 12000.0, 9000.0),
    ("crack", "severe"): (12000.0, 24000.0, 17500.0),
    ("glass_shatter", "minor"): (4500.0, 8500.0, 6500.0),
    ("glass_shatter", "moderate"): (7500.0, 14000.0, 10500.0),
    ("glass_shatter", "severe"): (12000.0, 25000.0, 18000.0),
    ("lamp_broken", "minor"): (3000.0, 6500.0, 4500.0),
    ("lamp_broken", "moderate"): (6000.0, 13000.0, 9000.0),
    ("lamp_broken", "severe"): (12000.0, 26000.0, 18000.0),
    ("tire_flat", "minor"): (500.0, 1500.0, 1000.0),
    ("tire_flat", "moderate"): (3500.0, 7500.0, 5500.0),
    ("tire_flat", "severe"): (6500.0, 14000.0, 9500.0),
}


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def _redact_secret(text: str, secret: Optional[str]) -> str:
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def _is_transient_or_unavailable(err_text: str) -> bool:
    upper = err_text.upper()
    return any(
        token in upper
        for token in ("503", "504", "429", "UNAVAILABLE", "DEADLINE_EXCEEDED", "TIMEOUT", "404", "NOT_FOUND")
    )


def _infer_fallback_severity(confidence: float) -> AiSeverityEnum:
    if confidence >= 0.80:
        return AiSeverityEnum.MODERATE
    return AiSeverityEnum.MINOR


class AiOnlyGeminiService:
    """Isolated multimodal Gemini assessment and explanation service for AI_ONLY_DEMO."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: Optional[str] = None,
        client: Optional[Any] = None,
        load_env_file: bool = True,
        timeout_ms: int = 10000,
        max_retries: int = 0,
        retry_delay_seconds: float = 0.4,
        allow_model_fallback: bool = True,
    ) -> None:
        if load_env_file and load_dotenv is not None:
            load_dotenv(override=False)
        self._explicit_api_key = api_key
        self._explicit_model_id = model_id
        self._injected_client = client
        self._timeout_ms = max(1000, int(timeout_ms))
        self._max_retries = max(0, int(max_retries))
        self._retry_delay_seconds = max(0.0, float(retry_delay_seconds))
        self._allow_model_fallback = bool(allow_model_fallback)

    def _resolve_api_key(self) -> Optional[str]:
        if self._explicit_api_key is not None:
            cleaned = self._explicit_api_key.strip()
            return cleaned or None
        env_key = os.environ.get("GEMINI_API_KEY", "").strip()
        return env_key or None

    def resolve_model_id(self) -> str:
        if self._explicit_model_id and self._explicit_model_id.strip():
            return self._explicit_model_id.strip()
        env_model = os.environ.get("GEMINI_MODEL_ID", "").strip()
        return env_model or DEFAULT_GEMINI_MODEL_ID

    def _build_client(self, api_key: str) -> tuple[Any, Any]:
        from google.genai import types

        if self._injected_client is not None:
            return self._injected_client, types
        from google import genai

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=self._timeout_ms),
        )
        return client, types

    def _invoke_with_retry_and_fallback(
        self,
        contents: Any,
        system_instruction: str,
        response_mime_type: Optional[str] = None,
        temperature: float = 0.15,
    ) -> tuple[bool, Optional[str], str, Optional[str], Optional[str]]:
        """
        Execute Gemini generate_content with timeout, bounded transient retries, and
        optional fallback models. Never leaks API keys.

        Returns: (ok, text, requested_model, model_used, error_notice)
        """
        requested_model = self.resolve_model_id()
        api_key = self._resolve_api_key()
        if not api_key and self._injected_client is None:
            return (
                False,
                None,
                requested_model,
                None,
                "GEMINI_API_KEY is not configured; using deterministic fallback.",
            )

        try:
            client, types = self._build_client(api_key or "")
        except Exception as exc:
            return (
                False,
                None,
                requested_model,
                None,
                f"Failed to initialize Gemini client ({_redact_secret(str(exc), api_key)}); using deterministic fallback.",
            )

        candidates: list[str] = [requested_model]
        if self._allow_model_fallback:
            for alt in FALLBACK_CANDIDATE_MODELS:
                if alt not in candidates:
                    candidates.append(alt)

        errors: list[str] = []
        for model_name in candidates:
            attempts = self._max_retries + 1 if model_name == requested_model else 1
            for attempt in range(attempts):
                try:
                    config_kwargs: dict[str, Any] = {
                        "system_instruction": system_instruction,
                        "temperature": temperature,
                    }
                    if response_mime_type:
                        config_kwargs["response_mime_type"] = response_mime_type

                    resp = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(**config_kwargs),
                    )
                    text = getattr(resp, "text", None)
                    if isinstance(text, str) and text.strip():
                        notice = (
                            f"Primary model '{requested_model}' was unavailable; served live via '{model_name}'."
                            if model_name != requested_model
                            else None
                        )
                        return True, text.strip(), requested_model, model_name, notice
                    errors.append(f"{model_name}: empty response body")
                    break
                except Exception as exc:
                    safe_err = _redact_secret(str(exc), api_key)
                    errors.append(f"{model_name}: {safe_err[:220]}")
                    if attempt + 1 < attempts and _is_transient_or_unavailable(safe_err):
                        if self._retry_delay_seconds > 0:
                            time.sleep(self._retry_delay_seconds)
                        continue
                    break

        combined = " | ".join(errors) if errors else "Unknown Gemini API failure"
        return (
            False,
            None,
            requested_model,
            None,
            f"Gemini request failed ({combined}); using deterministic fallback.",
        )

    def test_connection(self) -> dict[str, Any]:
        """Run a lightweight real JSON connectivity check against the configured Gemini model."""
        ok, text, requested_model, model_used, notice = self._invoke_with_retry_and_fallback(
            contents='Respond strictly with JSON: {"connection_ok": true}',
            system_instruction="Respond only with valid JSON.",
            response_mime_type="application/json",
            temperature=0.0,
        )
        return {
            "ok": ok,
            "requested_model": requested_model,
            "model_used": model_used,
            "status": AiGeminiCallStatus.GEMINI_LIVE.value if ok else AiGeminiCallStatus.FALLBACK_DETERMINISTIC.value,
            "raw_response_excerpt": text[:300] if text else None,
            "notice": notice,
        }

    def generate_preliminary_explanation(
        self,
        pricing: PricingResponse,
        detection_batch: Optional[DamageDetectionBatch],
        perception_available: bool,
    ) -> AiNarrativeBlock:
        """Generate a preliminary AI overview after YOLO detection and before repair pricing."""
        detections = detection_batch.detections if detection_batch is not None else ()
        payload = {
            "workflow_mode": "AI_ONLY_DEMO",
            "vehicle_specifications": dict(pricing.features_used),
            "tier1_base_price_inr": pricing.predicted_base_price,
            "tier1_is_out_of_vocabulary": pricing.is_out_of_vocabulary,
            "perception_available": perception_available,
            "detection_batch_status": detection_batch.status.value if detection_batch else "PERCEPTION_UNAVAILABLE",
            "raw_detections": [
                {
                    "damage_id": d.detection_id,
                    "damage_class": d.damage_class.value,
                    "confidence": round(d.confidence, 4),
                    "vehicle_view": d.vehicle_view.value,
                }
                for d in detections
            ],
        }
        ok, text, req_model, used_model, notice = self._invoke_with_retry_and_fallback(
            contents=json.dumps(payload, indent=2, sort_keys=True),
            system_instruction=_PRELIM_SYSTEM_PROMPT,
            temperature=0.2,
        )
        if ok and text:
            return AiNarrativeBlock(
                status=AiGeminiCallStatus.GEMINI_LIVE,
                requested_model=req_model,
                model_used=used_model,
                markdown=text,
                notice=notice,
                raw_response_excerpt=text[:400],
            )

        det_summary = (
            ", ".join(f"`{d.damage_class.value}` ({d.confidence:.2f}, {d.vehicle_view.value})" for d in detections)
            if detections
            else "None detected"
        )
        fallback_md = (
            "### Preliminary AI Inspection Summary (Deterministic Fallback)\n\n"
            f"*Notice: {notice}*\n\n"
            f"- **Tier 1 Undamaged Base Price:** INR {pricing.predicted_base_price:,.2f}\n"
            f"- **Perception Status:** `{'AVAILABLE' if perception_available else 'PERCEPTION_UNAVAILABLE'}`\n"
            f"- **Raw YOLO Candidates:** {det_summary}\n"
            "- **Next Stage:** Multimodal damage severity assessment and provisional deduction check."
        )
        return AiNarrativeBlock(
            status=AiGeminiCallStatus.FALLBACK_DETERMINISTIC,
            requested_model=req_model,
            model_used=None,
            markdown=fallback_md,
            notice=notice,
        )

    @staticmethod
    def _build_fallback_assessments(
        detections: Sequence[DamageDetection],
        perception_available: bool,
        uploaded_images_count: int,
    ) -> tuple[AiDamageAssessmentItem, ...]:
        if not detections:
            return ()
        items: list[AiDamageAssessmentItem] = []
        for det in detections:
            sev = _infer_fallback_severity(det.confidence)
            cost_min, cost_max, ded = _FALLBACK_COST_GUIDE[(det.damage_category if hasattr(det, "damage_category") else det.damage_class.value, sev.value)]
            uncertainty = (
                "Low YOLO confidence near 0.25 threshold; visual verification recommended."
                if det.confidence < 0.45
                else "Estimated deterministically without live Gemini multimodal response."
            )
            if not perception_available and uploaded_images_count == 0:
                uncertainty = "No images or perception available."
            items.append(
                AiDamageAssessmentItem(
                    damage_id=det.detection_id,
                    damage_category=det.damage_class,
                    estimated_severity=sev,
                    visual_observations=(
                        f"YOLO11s detected '{det.damage_class.value}' on view '{det.vehicle_view.value}' "
                        f"(confidence {det.confidence:.2f})."
                    ),
                    estimated_repair_cost_min=cost_min,
                    estimated_repair_cost_max=cost_max,
                    suggested_deduction=ded,
                    uncertainty=uncertainty,
                    explanation=(
                        f"Deterministic fallback provisional estimate for visible '{det.damage_class.value}' "
                        f"({sev.value} heuristic tier)."
                    ),
                    source_image_id=det.image_id,
                    source_vehicle_view=det.vehicle_view,
                    yolo_confidence=det.confidence,
                    bbox_xyxy=det.bbox_xyxy,
                )
            )
        return tuple(items)

    @staticmethod
    def _parse_and_validate_assessments(
        raw_text: str,
        detections: Sequence[DamageDetection],
    ) -> tuple[bool, tuple[AiDamageAssessmentItem, ...], tuple[str, ...]]:
        """
        Strictly parse and validate Gemini JSON output into AiDamageAssessmentItem tuples.
        Rejects missing fields, negative costs, min > max, NaN/Inf, or invalid damage classes.
        """
        cleaned = _strip_json_fences(raw_text)
        try:
            decoded = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            return False, (), (f"Malformed Gemini JSON output: {exc}",)

        if isinstance(decoded, list):
            raw_list = decoded
        elif isinstance(decoded, dict) and isinstance(decoded.get("assessments"), list):
            raw_list = decoded["assessments"]
        else:
            return False, (), ("Gemini JSON missing top-level 'assessments' list.",)

        det_by_id = {det.detection_id: det for det in detections}
        required_fields = (
            "damage_id",
            "damage_category",
            "estimated_severity",
            "visual_observations",
            "estimated_repair_cost_min",
            "estimated_repair_cost_max",
            "suggested_deduction",
            "uncertainty",
            "explanation",
        )

        validated: list[AiDamageAssessmentItem] = []
        warnings: list[str] = []

        for idx, entry in enumerate(raw_list):
            if not isinstance(entry, dict):
                return False, (), (f"Assessment entry #{idx} is not a JSON object.",)
            missing = [f for f in required_fields if f not in entry or entry[f] is None]
            if missing:
                return False, (), (f"Assessment entry #{idx} missing required fields: {missing}",)

            dmg_id = str(entry["damage_id"]).strip()
            matched_det = det_by_id.get(dmg_id)
            if detections and matched_det is None and len(raw_list) == len(detections):
                matched_det = detections[idx]
                dmg_id = matched_det.detection_id
                warnings.append(f"Aligned assessment #{idx} damage_id to YOLO '{dmg_id}'.")

            try:
                category = CarDDDamageClass(str(entry["damage_category"]).strip().lower())
                severity = AiSeverityEnum(str(entry["estimated_severity"]).strip().lower())
                dup_flag = bool(entry.get("is_duplicate", False))
                dup_ref_raw = entry.get("duplicate_of_damage_id")
                dup_ref = str(dup_ref_raw).strip() if dup_ref_raw else None
                item = AiDamageAssessmentItem(
                    damage_id=dmg_id,
                    damage_category=category,
                    estimated_severity=severity,
                    visual_observations=str(entry["visual_observations"]).strip(),
                    estimated_repair_cost_min=float(entry["estimated_repair_cost_min"]),
                    estimated_repair_cost_max=float(entry["estimated_repair_cost_max"]),
                    suggested_deduction=float(entry["suggested_deduction"]),
                    uncertainty=str(entry["uncertainty"]).strip(),
                    explanation=str(entry["explanation"]).strip(),
                    is_duplicate=dup_flag or (dup_ref is not None),
                    duplicate_of_damage_id=dup_ref,
                    source_image_id=matched_det.image_id if matched_det else None,
                    source_vehicle_view=matched_det.vehicle_view if matched_det else VehicleView.UNSPECIFIED,
                    yolo_confidence=matched_det.confidence if matched_det else None,
                    bbox_xyxy=matched_det.bbox_xyxy if matched_det else None,
                )
            except Exception as exc:
                return False, (), (f"Assessment entry #{idx} failed schema validation: {exc}",)
            validated.append(item)

        if detections and not validated:
            return False, (), ("YOLO reported detections but Gemini returned zero assessment entries.",)

        return True, tuple(validated), tuple(warnings)

    def assess_damage(
        self,
        pricing: PricingResponse,
        detection_batch: Optional[DamageDetectionBatch],
        uploaded_images: Sequence[UploadedImage],
        perception_available: bool,
    ) -> AiDamageAssessmentBatch:
        """Assess YOLO detections + vehicle images with Gemini multimodal JSON output or honest fallback."""
        detections = detection_batch.detections if detection_batch is not None else ()
        requested_model = self.resolve_model_id()

        if not uploaded_images and not detections:
            return AiDamageAssessmentBatch(
                status=AiGeminiCallStatus.FALLBACK_DETERMINISTIC,
                requested_model=requested_model,
                model_used=None,
                assessments=(),
                parsed_valid=True,
                notice="No vehicle images were uploaded; AI visual damage assessment skipped without inventing defects.",
            )

        context_payload = {
            "vehicle_specifications": dict(pricing.features_used),
            "tier1_base_price_inr": pricing.predicted_base_price,
            "perception_available": perception_available,
            "uploaded_images": [
                {
                    "image_id": img.image_id,
                    "file_name": img.file_name,
                    "vehicle_view": img.vehicle_view.value,
                    "dimensions": f"{img.width}x{img.height}",
                }
                for img in uploaded_images
            ],
            "yolo_candidates": [
                {
                    "damage_id": d.detection_id,
                    "image_id": d.image_id,
                    "vehicle_view": d.vehicle_view.value,
                    "damage_category": d.damage_class.value,
                    "yolo_confidence": round(d.confidence, 4),
                    "bbox_xyxy": [round(v, 4) for v in d.bbox_xyxy],
                }
                for d in detections
            ],
        }

        contents: list[Any] = [
            "Assess each YOLO damage candidate (or report visual uncertainty if images are blurry/dark or have no visible defects). "
            "Payload JSON:\n" + json.dumps(context_payload, indent=2, sort_keys=True)
        ]

        if self._injected_client is None:
            from google.genai import types

            for img in list(uploaded_images)[:6]:
                contents.append(types.Part.from_bytes(data=img.image_bytes, mime_type=img.mime_type))

        ok, raw_text, req_model, used_model, api_notice = self._invoke_with_retry_and_fallback(
            contents=contents,
            system_instruction=_ASSESSMENT_SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.1,
        )

        if ok and raw_text:
            valid, parsed_items, warnings = self._parse_and_validate_assessments(raw_text, detections)
            if valid:
                return AiDamageAssessmentBatch(
                    status=AiGeminiCallStatus.GEMINI_LIVE,
                    requested_model=req_model,
                    model_used=used_model,
                    assessments=parsed_items,
                    raw_response_excerpt=raw_text[:800],
                    parsed_valid=True,
                    validation_warnings=warnings,
                    notice=api_notice,
                )
            fallback_items = self._build_fallback_assessments(detections, perception_available, len(uploaded_images))
            warn_msg = "; ".join(warnings)
            return AiDamageAssessmentBatch(
                status=AiGeminiCallStatus.FALLBACK_DETERMINISTIC,
                requested_model=req_model,
                model_used=used_model,
                assessments=fallback_items,
                raw_response_excerpt=raw_text[:500],
                parsed_valid=False,
                validation_warnings=warnings,
                notice=f"Gemini JSON validation failed ({warn_msg}); using deterministic fallback.",
            )

        fallback_items = self._build_fallback_assessments(detections, perception_available, len(uploaded_images))
        return AiDamageAssessmentBatch(
            status=AiGeminiCallStatus.FALLBACK_DETERMINISTIC,
            requested_model=req_model,
            model_used=None,
            assessments=fallback_items,
            parsed_valid=True,
            notice=api_notice,
        )

    def generate_final_explanation(
        self,
        pricing: PricingResponse,
        detection_batch: Optional[DamageDetectionBatch],
        assessment_batch: AiDamageAssessmentBatch,
        provisional_valuation: AiProvisionalValuation,
    ) -> AiNarrativeBlock:
        """Generate the final AI-only appraisal narrative strictly matching provisional valuation numbers."""
        payload = {
            "workflow_mode": "AI_ONLY_DEMO",
            "valuation_status": provisional_valuation.status,
            "original_catboost_base_price_inr": pricing.predicted_base_price,
            "raw_yolo_detections_count": len(detection_batch.detections) if detection_batch else 0,
            "damage_assessment_status": assessment_batch.status.value,
            "assessed_defects": [
                {
                    "damage_id": item.damage_id,
                    "damage_category": item.damage_category.value,
                    "estimated_severity": item.estimated_severity.value,
                    "estimated_repair_cost_min": item.estimated_repair_cost_min,
                    "estimated_repair_cost_max": item.estimated_repair_cost_max,
                    "applied_deduction": item.applied_deduction,
                    "is_duplicate": item.is_duplicate,
                    "uncertainty": item.uncertainty,
                }
                for item in assessment_batch.assessments
            ],
            "total_repair_cost_min_inr": provisional_valuation.total_repair_cost_min_inr,
            "total_repair_cost_max_inr": provisional_valuation.total_repair_cost_max_inr,
            "total_ai_estimated_deduction_inr": provisional_valuation.total_ai_estimated_deduction_inr,
            "provisional_adjusted_value_inr": provisional_valuation.provisional_adjusted_value_inr,
            "disclaimer": provisional_valuation.disclaimer,
        }
        ok, text, req_model, used_model, notice = self._invoke_with_retry_and_fallback(
            contents=json.dumps(payload, indent=2, sort_keys=True),
            system_instruction=_FINAL_SYSTEM_PROMPT,
            temperature=0.2,
        )
        if ok and text:
            return AiNarrativeBlock(
                status=AiGeminiCallStatus.GEMINI_LIVE,
                requested_model=req_model,
                model_used=used_model,
                markdown=text,
                notice=notice,
                raw_response_excerpt=text[:600],
            )

        defect_lines = (
            "\n".join(
                f"- `{a.damage_category.value}` (`{a.estimated_severity.value}`): "
                f"Est. Repair INR {a.estimated_repair_cost_min:,.0f}–{a.estimated_repair_cost_max:,.0f}, "
                f"Applied Deduction INR {a.applied_deduction:,.0f}"
                + (" *(duplicate suppressed)*" if a.is_duplicate else "")
                for a in assessment_batch.assessments
            )
            if assessment_batch.assessments
            else "- No visible defects assessed."
        )
        fallback_md = (
            "### Final AI Appraisal Report (Deterministic Fallback)\n\n"
            f"*Notice: {notice}*\n\n"
            f"- **Original CatBoost Base Price:** INR {pricing.predicted_base_price:,.2f}\n"
            f"- **Estimated Repair Cost Range:** INR {provisional_valuation.total_repair_cost_min_inr:,.2f} – "
            f"INR {provisional_valuation.total_repair_cost_max_inr:,.2f}\n"
            f"- **Total AI-Estimated Deduction:** INR {provisional_valuation.total_ai_estimated_deduction_inr:,.2f}\n"
            f"- **Provisional Adjusted Value (`{provisional_valuation.status}`):** "
            f"INR {provisional_valuation.provisional_adjusted_value_inr:,.2f}\n\n"
            f"**Assessed Damage Breakdown**\n{defect_lines}\n\n"
            f"*{provisional_valuation.disclaimer}*"
        )
        return AiNarrativeBlock(
            status=AiGeminiCallStatus.FALLBACK_DETERMINISTIC,
            requested_model=req_model,
            model_used=None,
            markdown=fallback_md,
            notice=notice,
        )
