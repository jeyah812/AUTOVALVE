"""
AutoValue v2 - Core Pricing Schemas (Pydantic v2)
File: AutoValue_v2/05_backend/schemas.py
"""

from __future__ import annotations
from typing import Literal, Optional, Any, Dict
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, field_validator, ConfigDict


# Exact 11-feature column ordering required by models/catboost_price_model.pkl
CATBOOST_PIPELINE_FEATURE_ORDER = [
    "brand",
    "model",
    "vehicle_age",
    "km_driven",
    "seller_type",
    "fuel_type",
    "transmission_type",
    "mileage",
    "engine",
    "max_power",
    "seats"
]

# Canonical 32 Brands from trained CatBoost OneHotEncoder
TRAINED_BRANDS = [
    "Audi", "BMW", "Bentley", "Datsun", "Ferrari", "Force", "Ford", "Honda",
    "Hyundai", "ISUZU", "Isuzu", "Jaguar", "Jeep", "Kia", "Land Rover", "Lexus",
    "MG", "Mahindra", "Maruti", "Maserati", "Mercedes-AMG", "Mercedes-Benz",
    "Mini", "Nissan", "Porsche", "Renault", "Rolls-Royce", "Skoda", "Tata",
    "Toyota", "Volkswagen", "Volvo"
]

# Canonical 120 Models from trained CatBoost OneHotEncoder
TRAINED_MODELS = [
    "3", "5", "6", "7", "A4", "A6", "A8", "Alto", "Altroz", "Alturas", "Amaze",
    "Aspire", "Aura", "Baleno", "Bolero", "C", "C-Class", "CLS", "CR", "CR-V",
    "Camry", "Carnival", "Cayenne", "Celerio", "Ciaz", "City", "Civic", "Compass",
    "Continental", "Cooper", "Creta", "D-Max", "Duster", "Dzire LXI", "Dzire VXI",
    "Dzire ZXI", "E-Class", "ES", "Ecosport", "Eeco", "Elantra", "Endeavour",
    "Ertiga", "F-PACE", "Figo", "Fortuner", "Freestyle", "GL-Class", "GLS", "GO",
    "GTC4Lusso", "Ghibli", "Ghost", "Glanza", "Grand", "Gurkha", "Harrier",
    "Hector", "Hexa", "Ignis", "Innova", "Jazz", "KUV", "KUV100", "KWID", "Kicks",
    "MUX", "Macan", "Marazzo", "NX", "Nexon", "Octavia", "Panamera", "Polo", "Q7",
    "Quattroporte", "RX", "Rapid", "RediGO", "Rover", "S-Class", "S-Presso", "S90",
    "Safari", "Santro", "Scorpio", "Seltos", "Superb", "Swift", "Swift Dzire",
    "Thar", "Tiago", "Tigor", "Triber", "Tucson", "Vento", "Venue", "Verna",
    "Vitara", "WR-V", "Wagon R", "Wrangler", "X-Trail", "X1", "X3", "X4", "X5",
    "XC", "XC60", "XC90", "XE", "XF", "XL6", "XUV300", "XUV500", "Yaris", "Z4",
    "i10", "i20", "redi-GO"
]

# Fast case-insensitive lookup dictionaries for canonical vocabulary preservation
BRAND_LOOKUP: Dict[str, str] = {b.lower(): b for b in TRAINED_BRANDS}
MODEL_LOOKUP: Dict[str, str] = {m.lower(): m for m in TRAINED_MODELS}


class VehicleSpecification(BaseModel):
    """
    Validates vehicle specifications against physical domain constraints.
    Preserves exact 11 CatBoost features.

    Required fields:
        - brand: Manufacturer name (e.g. Maruti, Hyundai, BMW, MG)
        - model: Vehicle model name (e.g. Swift, i20, CR-V, XUV500)
        - vehicle_age: Age in years [0, 30]
        - km_driven: Total odometer reading [100, 1,000,000]
        - seller_type: 'Dealer', 'Individual', or 'Trustmark Dealer'
        - fuel_type: 'Diesel', 'Petrol', 'CNG', 'LPG', or 'Electric'
        - transmission_type: 'Manual' or 'Automatic'

    Optional numeric fields:
        - mileage: Fuel economy in kmpl [1.0, 60.0]
        - engine: Displacement in CC [500.0, 8000.0]
        - max_power: Engine power in bhp [15.0, 1000.0]
        - seats: Seating capacity [2.0, 14.0]

    Missing optional numeric fields pass as np.nan to activate the trained pipeline's
    internal SimpleImputer(strategy='median') natively.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Required Operational Specifications
    brand: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Automobile manufacturer name"
    )

    model: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Vehicle model designation"
    )

    vehicle_age: int = Field(
        ...,
        ge=0,
        le=30,
        description="Vehicle age in years from registration (0 to 30)"
    )

    km_driven: int = Field(
        ...,
        ge=100,
        le=1_000_000,
        description="Total distance driven in kilometers (100 to 1,000,000)"
    )

    seller_type: Literal["Dealer", "Individual", "Trustmark Dealer"] = Field(
        ...,
        description="Seller classification"
    )

    fuel_type: Literal["Diesel", "Petrol", "CNG", "LPG", "Electric"] = Field(
        ...,
        description="Powertrain propulsion classification"
    )

    transmission_type: Literal["Manual", "Automatic"] = Field(
        ...,
        description="Gearbox transmission type"
    )

    # Optional Technical Powertrain Specifications
    mileage: Optional[float] = Field(
        default=None,
        ge=1.0,
        le=60.0,
        description="Fuel economy in kmpl or km/kg (Optional: defaults to model median imputation)"
    )

    engine: Optional[float] = Field(
        default=None,
        ge=500.0,
        le=8000.0,
        description="Engine displacement in CC (Optional: defaults to model median imputation)"
    )

    max_power: Optional[float] = Field(
        default=None,
        ge=15.0,
        le=1000.0,
        description="Maximum engine power in bhp (Optional: defaults to model median imputation)"
    )

    seats: Optional[float] = Field(
        default=None,
        ge=2.0,
        le=14.0,
        description="Seating capacity (Optional: defaults to model median imputation)"
    )

    @field_validator("brand", mode="before")
    @classmethod
    def normalize_brand(cls, v: Any) -> str:
        if isinstance(v, str):
            cleaned = v.strip()
            if not cleaned:
                raise ValueError("Brand cannot be empty or whitespace.")
            # Resolve against canonical training vocabulary case-insensitively
            lower_k = cleaned.lower()
            if lower_k in BRAND_LOOKUP:
                return BRAND_LOOKUP[lower_k]
            # If not in training vocabulary, preserve user string cleanly
            return cleaned
        raise ValueError("Brand must be a text string.")

    @field_validator("model", mode="before")
    @classmethod
    def normalize_model(cls, v: Any) -> str:
        if isinstance(v, str):
            cleaned = v.strip()
            if not cleaned:
                raise ValueError("Model cannot be empty or whitespace.")
            # Resolve against canonical training vocabulary case-insensitively
            lower_k = cleaned.lower()
            if lower_k in MODEL_LOOKUP:
                return MODEL_LOOKUP[lower_k]
            # If not in training vocabulary, preserve user string cleanly
            return cleaned
        raise ValueError("Model must be a text string.")

    @property
    def is_known_brand(self) -> bool:
        """Returns True if the brand is present in the training vocabulary."""
        return self.brand.lower() in BRAND_LOOKUP

    @property
    def is_known_model(self) -> bool:
        """Returns True if the model is present in the training vocabulary."""
        return self.model.lower() in MODEL_LOOKUP

    @property
    def is_out_of_vocabulary(self) -> bool:
        """Returns True if either brand or model is unseen in training vocabulary."""
        return not (self.is_known_brand and self.is_known_model)

    def to_clean_dict(self) -> dict[str, Any]:
        """
        Returns a clean Python dictionary representing the specifications.
        Omitted optional fields are set to None (safe for JSON serialization).
        """
        return {
            "brand": self.brand,
            "model": self.model,
            "vehicle_age": self.vehicle_age,
            "km_driven": self.km_driven,
            "seller_type": self.seller_type,
            "fuel_type": self.fuel_type,
            "transmission_type": self.transmission_type,
            "mileage": self.mileage,
            "engine": self.engine,
            "max_power": self.max_power,
            "seats": self.seats,
        }

    def to_catboost_dict(self) -> dict[str, Any]:
        """
        Returns a dictionary formatted with the exact 11 features in the exact
        column order required by the pre-trained CatBoost pipeline.
        Missing numeric fields are represented as np.nan for pipeline SimpleImputer.
        """
        return {
            "brand": self.brand,
            "model": self.model,
            "vehicle_age": self.vehicle_age,
            "km_driven": self.km_driven,
            "seller_type": self.seller_type,
            "fuel_type": self.fuel_type,
            "transmission_type": self.transmission_type,
            "mileage": float(self.mileage) if self.mileage is not None else np.nan,
            "engine": float(self.engine) if self.engine is not None else np.nan,
            "max_power": float(self.max_power) if self.max_power is not None else np.nan,
            "seats": float(self.seats) if self.seats is not None else np.nan,
        }

    def to_catboost_dataframe(self) -> pd.DataFrame:
        """
        Constructs a single-row Pandas DataFrame matching the exact feature names,
        data types, and column ordering expected by the trained CatBoost pipeline.
        """
        data = self.to_catboost_dict()
        df = pd.DataFrame([data], columns=CATBOOST_PIPELINE_FEATURE_ORDER)
        return df


class PricingResponse(BaseModel):
    """
    Structured output payload emitted by PricingService.
    Adheres strictly to zero-fabrication rules: confidence intervals remain None
    with status PENDING_EMPIRICAL_CALIBRATION until empirical calibration is conducted.
    """
    model_config = ConfigDict(extra="forbid")

    predicted_base_price: float = Field(
        ...,
        gt=0,
        description="Predicted base market price in INR (unadjusted for damage, inverted via np.expm1)"
    )

    currency: Literal["INR"] = Field(
        default="INR",
        description="Currency code for the valuation"
    )

    model_identifier: str = Field(
        default="catboost_price_model_v1_0191ad31",
        description="Cryptographic identifier / version tag of the active CatBoost checkpoint"
    )

    prediction_status: Literal["SUCCESS", "FAILED"] = Field(
        default="SUCCESS",
        description="Status flag of the prediction execution"
    )

    confidence_interval_lower_bound: Optional[float] = Field(
        default=None,
        description="Lower bound of statistical interval (None: pending empirical calibration)"
    )

    confidence_interval_upper_bound: Optional[float] = Field(
        default=None,
        description="Upper bound of statistical interval (None: pending empirical calibration)"
    )

    confidence_interval_status: Literal["PENDING_EMPIRICAL_CALIBRATION"] = Field(
        default="PENDING_EMPIRICAL_CALIBRATION",
        description="Formal governance status noting confidence intervals are not yet empirically calibrated"
    )

    is_out_of_vocabulary: bool = Field(
        default=False,
        description="Indicates whether brand or model was absent from the training vocabulary"
    )

    out_of_vocabulary_warning: Optional[str] = Field(
        default=None,
        description="Advisory notice if brand or model is unseen; predictions rely on numeric powertrain attributes"
    )

    features_used: dict[str, Any] = Field(
        ...,
        description="Snapshot of the 11 feature values fed into the model pipeline (JSON compliant)"
    )

    inference_time_ms: float = Field(
        ...,
        ge=0,
        description="Inference execution latency in milliseconds"
    )

    log_prediction: float = Field(
        ...,
        description="Raw log-scale prediction ln(1 + selling_price) before expm1 inversion"
    )
