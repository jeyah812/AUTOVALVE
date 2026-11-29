"""
AutoValue v2 - Core Pricing Engine Service
File: AutoValue_v2/05_backend/pricing_service.py
"""

from __future__ import annotations
import time
from typing import Union, Optional, Any, List
import numpy as np
import pandas as pd
from pydantic import ValidationError

try:
    from .schemas import (
        VehicleSpecification,
        PricingResponse,
        CATBOOST_PIPELINE_FEATURE_ORDER,
    )
    from .exceptions import (
        PricingEngineError,
        InvalidSpecificationError,
        PredictionError,
        InvalidPredictionOutputError,
    )
    from .model_loader import (
        load_catboost_model,
        DEFAULT_CATBOOST_MODEL_PATH,
        EXPECTED_CATBOOST_SHA256,
    )
except (ImportError, ValueError):
    from schemas import (
        VehicleSpecification,
        PricingResponse,
        CATBOOST_PIPELINE_FEATURE_ORDER,
    )
    from exceptions import (
        PricingEngineError,
        InvalidSpecificationError,
        PredictionError,
        InvalidPredictionOutputError,
    )
    from model_loader import (
        load_catboost_model,
        DEFAULT_CATBOOST_MODEL_PATH,
        EXPECTED_CATBOOST_SHA256,
    )


class PricingService:
    """
    Production-ready pricing service that wraps the authentic CatBoost regression pipeline.

    Key Invariants:
        1. Base Price Only: Evaluates undamaged baseline market value; zero damage adjustments.
        2. Exact Feature Alignment: Feeds all 11 features in exact order expected by pipeline.
        3. Native Imputation: Maps missing optional specs (mileage, engine, max_power, seats)
           to np.nan, delegating median imputation to the trained ColumnTransformer.
        4. Target Inversion: Inverts log1p(price) predictions strictly via np.expm1().
        5. Calibration Governance: Confidence intervals remain None with status
           'PENDING_EMPIRICAL_CALIBRATION' to prevent speculative interval claims.
        6. JSON Safety: features_used records clean dict with None values, avoiding non-standard
           JSON NaN values.
    """

    MODEL_IDENTIFIER = "catboost_price_model_v1_0191ad31"

    def __init__(
        self,
        model_path: Optional[str] = None,
        verify_hash: bool = True,
        pipeline: Optional[Any] = None
    ) -> None:
        """
        Initializes the PricingService and loads the validated CatBoost model pipeline.

        Args:
            model_path: Optional custom path to model artifact. Defaults to models/catboost_price_model.pkl.
            verify_hash: Whether to cryptographically verify SHA-256 before loading.
            pipeline: Optional pre-loaded pipeline instance (primarily for testing dependency injection).
        """
        self.model_path = model_path or DEFAULT_CATBOOST_MODEL_PATH
        self.verify_hash = verify_hash

        if pipeline is not None:
            self._pipeline = pipeline
        else:
            self._pipeline = load_catboost_model(
                model_path=self.model_path,
                verify_hash=self.verify_hash
            )

    @property
    def pipeline(self) -> Any:
        """Returns the loaded scikit-learn/CatBoost pipeline instance."""
        return self._pipeline

    def predict_base_price(
        self,
        spec: Union[VehicleSpecification, dict[str, Any]]
    ) -> PricingResponse:
        """
        Computes the intact baseline market value in INR for a single vehicle specification.

        Args:
            spec: Validated VehicleSpecification instance or raw dictionary of specs.

        Returns:
            PricingResponse: Typed Pydantic payload containing predicted_base_price and metadata.

        Raises:
            InvalidSpecificationError: If raw dict fails schema validation or boundary checks.
            PredictionError: If model inference fails.
            InvalidPredictionOutputError: If model output is non-finite or non-positive.
        """
        # Validate input schema
        if isinstance(spec, dict):
            try:
                validated_spec = VehicleSpecification(**spec)
            except ValidationError as ve:
                raise InvalidSpecificationError(
                    f"Vehicle specification validation failed: {ve}"
                ) from ve
            except Exception as e:
                raise InvalidSpecificationError(
                    f"Invalid vehicle specification payload: {e}"
                ) from e
        elif isinstance(spec, VehicleSpecification):
            validated_spec = spec
        else:
            raise InvalidSpecificationError(
                f"Expected VehicleSpecification or dict, got: {type(spec).__name__}"
            )

        # Convert to single-row DataFrame with exact feature order and data types
        input_df = validated_spec.to_catboost_dataframe()

        # Execute inference and benchmark latency
        t_start = time.perf_counter()
        try:
            raw_log_preds = self._pipeline.predict(input_df)
        except Exception as e:
            raise PredictionError(f"CatBoost pipeline inference execution failed: {e}") from e
        t_end = time.perf_counter()

        latency_ms = (t_end - t_start) * 1000.0

        # Extract log prediction and invert via np.expm1
        try:
            pred_log = float(raw_log_preds[0])
        except (IndexError, TypeError, ValueError) as e:
            raise InvalidPredictionOutputError(
                f"Failed to extract scalar prediction from model output '{raw_log_preds}': {e}"
            ) from e

        if not np.isfinite(pred_log):
            raise InvalidPredictionOutputError(
                f"Model returned non-finite log prediction: {pred_log}"
            )

        predicted_inr = float(np.expm1(pred_log))

        if not np.isfinite(predicted_inr) or predicted_inr <= 0:
            raise InvalidPredictionOutputError(
                f"Calculated price in INR is non-positive or non-finite: {predicted_inr}"
            )

        # Check out-of-vocabulary status
        is_oov = validated_spec.is_out_of_vocabulary
        oov_warning = None
        if is_oov:
            unseen = []
            if not validated_spec.is_known_brand:
                unseen.append(f"brand '{validated_spec.brand}'")
            if not validated_spec.is_known_model:
                unseen.append(f"model '{validated_spec.model}'")
            oov_warning = (
                f"Out-of-vocabulary specification: {', '.join(unseen)} was not seen in the training dataset. "
                "OneHotEncoder will treat unseen categories as all-zeros; valuation relies primarily on numeric powertrain features."
            )

        # Build immutable structured response (use to_clean_dict() for JSON-compliant serialization)
        return PricingResponse(
            predicted_base_price=round(predicted_inr, 2),
            currency="INR",
            model_identifier=self.MODEL_IDENTIFIER,
            prediction_status="SUCCESS",
            confidence_interval_lower_bound=None,
            confidence_interval_upper_bound=None,
            confidence_interval_status="PENDING_EMPIRICAL_CALIBRATION",
            is_out_of_vocabulary=is_oov,
            out_of_vocabulary_warning=oov_warning,
            features_used=validated_spec.to_clean_dict(),
            inference_time_ms=round(latency_ms, 2),
            log_prediction=round(pred_log, 6),
        )

    def predict_batch(
        self,
        specs: List[Union[VehicleSpecification, dict[str, Any]]]
    ) -> List[PricingResponse]:
        """
        Executes high-throughput batch prediction for a collection of vehicle specifications.

        Args:
            specs: List of VehicleSpecification instances or raw dictionaries.

        Returns:
            List of PricingResponse instances.
        """
        if not specs:
            return []

        # Validate all specs and construct batch DataFrame
        validated_specs: List[VehicleSpecification] = []
        rows: List[dict[str, Any]] = []

        for idx, s in enumerate(specs):
            if isinstance(s, dict):
                try:
                    v_spec = VehicleSpecification(**s)
                except ValidationError as ve:
                    raise InvalidSpecificationError(
                        f"Validation failed for batch item at index {idx}: {ve}"
                    ) from ve
            elif isinstance(s, VehicleSpecification):
                v_spec = s
            else:
                raise InvalidSpecificationError(
                    f"Invalid type at batch index {idx}: {type(s).__name__}"
                )
            validated_specs.append(v_spec)
            rows.append(v_spec.to_catboost_dict())

        batch_df = pd.DataFrame(rows, columns=CATBOOST_PIPELINE_FEATURE_ORDER)

        # Batch forward inference
        t_start = time.perf_counter()
        try:
            raw_log_preds = self._pipeline.predict(batch_df)
        except Exception as e:
            raise PredictionError(f"Batch inference failed: {e}") from e
        t_end = time.perf_counter()

        avg_latency_ms = ((t_end - t_start) * 1000.0) / len(specs)

        # Invert predictions and construct responses
        responses: List[PricingResponse] = []
        for i, pred_log_val in enumerate(raw_log_preds):
            pred_log = float(pred_log_val)
            if not np.isfinite(pred_log):
                raise InvalidPredictionOutputError(
                    f"Non-finite log prediction at batch index {i}: {pred_log}"
                )
            pred_inr = float(np.expm1(pred_log))
            if not np.isfinite(pred_inr) or pred_inr <= 0:
                raise InvalidPredictionOutputError(
                    f"Non-positive price in INR at batch index {i}: {pred_inr}"
                )

            is_oov = validated_specs[i].is_out_of_vocabulary
            oov_warning = None
            if is_oov:
                unseen = []
                if not validated_specs[i].is_known_brand:
                    unseen.append(f"brand '{validated_specs[i].brand}'")
                if not validated_specs[i].is_known_model:
                    unseen.append(f"model '{validated_specs[i].model}'")
                oov_warning = (
                    f"Out-of-vocabulary specification: {', '.join(unseen)} was not seen in the training dataset. "
                    "OneHotEncoder will treat unseen categories as all-zeros; valuation relies primarily on numeric powertrain features."
                )

            responses.append(
                PricingResponse(
                    predicted_base_price=round(pred_inr, 2),
                    currency="INR",
                    model_identifier=self.MODEL_IDENTIFIER,
                    prediction_status="SUCCESS",
                    confidence_interval_lower_bound=None,
                    confidence_interval_upper_bound=None,
                    confidence_interval_status="PENDING_EMPIRICAL_CALIBRATION",
                    is_out_of_vocabulary=is_oov,
                    out_of_vocabulary_warning=oov_warning,
                    features_used=validated_specs[i].to_clean_dict(),
                    inference_time_ms=round(avg_latency_ms, 2),
                    log_prediction=round(pred_log, 6),
                )
            )

        return responses
