"""Optional read-only Gemini explanation layer with deterministic template fallback."""

from __future__ import annotations

import json
import os
from typing import Any, Optional

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - python-dotenv is optional at import time
    load_dotenv = None

try:
    from .appraisal_schemas import (
        GeminiExplanationResult,
        GeminiExplanationStatusEnum,
        IndicativeValuationRange,
        RepairEstimate,
    )
    from .review_schemas import GovernanceAuditLog, HumanReviewResult
    from .schemas import PricingResponse
except ImportError:
    from appraisal_schemas import (
        GeminiExplanationResult,
        GeminiExplanationStatusEnum,
        IndicativeValuationRange,
        RepairEstimate,
    )
    from review_schemas import GovernanceAuditLog, HumanReviewResult
    from schemas import PricingResponse

_SYSTEM_PROMPT = (
    "You are AutoValue Expert Auditor. Explain ONLY the verified factual figures in the JSON payload. "
    "STRICT RULES: "
    "1. NEVER invent, estimate, or extrapolate unlisted defects, damage severities, or repair costs. "
    "2. NEVER recalculate, round away, or override predicted_base_price or indicative valuation bounds. "
    "3. If tier3_repair_status is 'Repair estimate unavailable' or 'Skipped', clearly state why no deduction was applied. "
    "4. Keep Tier 1 base valuation, Tier 2 human-reviewed defect provenance, and Tier 3 repair status strictly separated. "
    "5. Format cleanly in Markdown with sections: Executive Summary, Tier 1 Base Valuation, Tier 2 Inspection & Review, Tier 3 Repair Governance."
)


class GeminiExplanationService:
    """
    Non-blocking read-only narrative generator backed by google-genai.
    Never modifies pricing predictions, detections, severities, defects, or governance state.
    """

    DEFAULT_CANDIDATE_MODELS = (
        "gemini-3.8-flash",
        "gemini-3.7-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash",
    )

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: Optional[str] = None,
        client: Optional[Any] = None,
        load_env_file: bool = True,
    ) -> None:
        if load_env_file and load_dotenv is not None:
            load_dotenv(override=False)
        self._explicit_api_key = api_key
        self._explicit_model_id = model_id
        self._injected_client = client

    def _resolve_api_key(self) -> Optional[str]:
        if self._explicit_api_key is not None:
            cleaned = self._explicit_api_key.strip()
            return cleaned or None
        env_key = os.environ.get("GEMINI_API_KEY", "").strip()
        return env_key or None

    def _resolve_model_id(self) -> str:
        if self._explicit_model_id and self._explicit_model_id.strip():
            return self._explicit_model_id.strip()
        env_model = os.environ.get("GEMINI_MODEL_ID", "").strip()
        return env_model or self.DEFAULT_CANDIDATE_MODELS[0]

    @staticmethod
    def build_factual_payload(
        pricing: PricingResponse,
        review_result: HumanReviewResult,
        repair_estimate: RepairEstimate,
        indicative_valuation: IndicativeValuationRange,
        governance_audit: GovernanceAuditLog,
    ) -> dict[str, Any]:
        """Build a read-only JSON-serializable summary of verified appraisal facts."""
        return {
            "vehicle_specifications": dict(pricing.features_used),
            "tier1_base_price_inr": pricing.predicted_base_price,
            "tier1_model_identifier": pricing.model_identifier,
            "tier1_confidence_interval_status": pricing.confidence_interval_status,
            "tier1_is_out_of_vocabulary": pricing.is_out_of_vocabulary,
            "tier1_out_of_vocabulary_warning": pricing.out_of_vocabulary_warning,
            "tier2_assessment_state": review_result.assessment_state.value,
            "tier2_perception_available": review_result.perception_available,
            "tier2_raw_detections_count": review_result.raw_detections_count,
            "tier2_rejected_detections_count": review_result.rejected_detections_count,
            "tier2_undamaged_confirmed": review_result.undamaged_confirmed,
            "tier2_confirmed_defects": [
                {
                    "defect_id": d.defect_id,
                    "damage_class": d.damage_class.value,
                    "severity": d.severity.value,
                    "source": d.source.value,
                    "vehicle_view": d.vehicle_view.value,
                    "notes": d.notes,
                }
                for d in review_result.confirmed_defects
            ],
            "tier3_repair_status": repair_estimate.status.value,
            "tier3_total_repair_min_inr": repair_estimate.total_repair_min,
            "tier3_total_repair_max_inr": repair_estimate.total_repair_max,
            "tier3_adjusted_min_inr": indicative_valuation.min_adjusted_price_inr,
            "tier3_adjusted_max_inr": indicative_valuation.max_adjusted_price_inr,
            "tier3_provenance_note": repair_estimate.provenance_note,
            "governance_compliant": governance_audit.governance_compliant,
            "governance_checks_passed": list(governance_audit.checks_passed),
        }

    @staticmethod
    def _build_fallback_markdown(
        payload: dict[str, Any],
        reason: str,
    ) -> str:
        specs = payload["vehicle_specifications"]
        base_price = payload["tier1_base_price_inr"]
        defects = payload["tier2_confirmed_defects"]
        defect_lines = (
            "\n".join(
                f"- `{d['damage_class']}` ({d['severity']}, view: `{d['vehicle_view']}`, source: `{d['source']}`)"
                for d in defects
            )
            if defects
            else "- None confirmed."
        )
        adj_min = payload["tier3_adjusted_min_inr"]
        adj_max = payload["tier3_adjusted_max_inr"]
        adj_text = (
            f"INR {adj_min:,.2f} - INR {adj_max:,.2f}"
            if adj_min is not None and adj_max is not None
            else "Unavailable / Not Applied"
        )
        return (
            "### Deterministic Appraisal Summary (Gemini Standby)\n\n"
            f"*Narrative fallback notice: {reason}*\n\n"
            f"- **Vehicle:** {specs.get('brand')} {specs.get('model')} "
            f"({specs.get('vehicle_age')} yrs, {int(specs.get('km_driven', 0)):,} km, "
            f"{specs.get('fuel_type')}, {specs.get('transmission_type')})\n"
            f"- **Tier 1 Undamaged Base Price:** INR {base_price:,.2f} "
            f"(`{payload['tier1_confidence_interval_status']}`)\n"
            f"- **Tier 2 Assessment State:** `{payload['tier2_assessment_state']}` "
            f"(Raw detections: {payload['tier2_raw_detections_count']}, "
            f"Rejected: {payload['tier2_rejected_detections_count']}, "
            f"Confirmed: {len(defects)})\n"
            f"- **Tier 3 Repair Status:** `{payload['tier3_repair_status']}`\n"
            f"- **Indicative Adjusted Range:** {adj_text}\n"
            f"- **Tier 3 Governance Note:** {payload['tier3_provenance_note']}\n\n"
            f"**Confirmed Defects Inventory**\n{defect_lines}"
        )

    def generate_explanation(
        self,
        pricing: PricingResponse,
        review_result: HumanReviewResult,
        repair_estimate: RepairEstimate,
        indicative_valuation: IndicativeValuationRange,
        governance_audit: GovernanceAuditLog,
    ) -> GeminiExplanationResult:
        """Generate an objective Markdown explanation with graceful non-blocking fallback."""
        payload = self.build_factual_payload(
            pricing=pricing,
            review_result=review_result,
            repair_estimate=repair_estimate,
            indicative_valuation=indicative_valuation,
            governance_audit=governance_audit,
        )

        api_key = self._resolve_api_key()
        if not api_key and self._injected_client is None:
            reason = "GEMINI_API_KEY is not configured; using deterministic fallback."
            return GeminiExplanationResult(
                status=GeminiExplanationStatusEnum.FALLBACK_TEMPLATE,
                model_used=None,
                narrative_markdown=self._build_fallback_markdown(payload, reason),
                notice=reason,
            )

        model_id = self._resolve_model_id()
        try:
            if self._injected_client is not None:
                client = self._injected_client
                from google.genai import types
            else:
                from google import genai
                from google.genai import types

                client = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=25000),
                )

            prompt_body = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False)
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=prompt_body,
                    config=types.GenerateContentConfig(
                        system_instruction=_SYSTEM_PROMPT,
                        temperature=0.2,
                    ),
                )
            except Exception as inner_exc:
                if "404" in str(inner_exc) and model_id != "gemini-1.5-flash":
                    model_id = "gemini-1.5-flash"
                    response = client.models.generate_content(
                        model=model_id,
                        contents=prompt_body,
                        config=types.GenerateContentConfig(
                            system_instruction=_SYSTEM_PROMPT,
                            temperature=0.2,
                        ),
                    )
                else:
                    raise

            text = getattr(response, "text", None)
            if isinstance(text, str) and text.strip():
                return GeminiExplanationResult(
                    status=GeminiExplanationStatusEnum.GEMINI_LIVE,
                    model_used=model_id,
                    narrative_markdown=text.strip(),
                    notice=None,
                )

            reason = "Gemini returned an empty response; using deterministic fallback."
            return GeminiExplanationResult(
                status=GeminiExplanationStatusEnum.FALLBACK_TEMPLATE,
                model_used=model_id,
                narrative_markdown=self._build_fallback_markdown(payload, reason),
                notice=reason,
            )
        except Exception as exc:
            err_msg = str(exc)
            if api_key and api_key in err_msg:
                err_msg = err_msg.replace(api_key, "[REDACTED]")
            reason = f"Gemini request failed ({err_msg}); using deterministic fallback."
            return GeminiExplanationResult(
                status=GeminiExplanationStatusEnum.FALLBACK_TEMPLATE,
                model_used=model_id,
                narrative_markdown=self._build_fallback_markdown(payload, reason),
                notice=reason,
            )
