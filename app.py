import os
import sys
import json
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Tuple
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import joblib
import torch
from ultralytics import YOLO
import gradio as gr

import gradio_client.utils
import starlette.templating

# ------------------------------------------------------------------------------
# SCHEMA & ASGI COMPATIBILITY GUARDS (Idempotent for repeated execution)
# ------------------------------------------------------------------------------
# 1. Gradio JSON-Schema boolean guard (idempotent)
if not hasattr(gradio_client.utils, "_autovalue_original_json_schema_to_python_type"):
    gradio_client.utils._autovalue_original_json_schema_to_python_type = gradio_client.utils._json_schema_to_python_type

def _safe_json_schema_to_python_type(schema, defs):
    if isinstance(schema, bool):
        return "Any"
    return gradio_client.utils._autovalue_original_json_schema_to_python_type(schema, defs)

gradio_client.utils._json_schema_to_python_type = _safe_json_schema_to_python_type

# 2. Starlette TemplateResponse compatibility (idempotent with class-level sentinel)
if not hasattr(starlette.templating.Jinja2Templates, "_autovalue_original_template_response"):
    starlette.templating.Jinja2Templates._autovalue_original_template_response = (
        starlette.templating.Jinja2Templates.TemplateResponse
    )

def _compat_TemplateResponse(self, *args, **kwargs):
    orig_fn = starlette.templating.Jinja2Templates._autovalue_original_template_response
    if len(args) >= 2 and isinstance(args[0], str) and isinstance(args[1], dict):
        name = args[0]
        context = args[1]
        request = context.get("request")
        return orig_fn(self, request, name, context, **kwargs)
    return orig_fn(self, *args, **kwargs)

starlette.templating.Jinja2Templates.TemplateResponse = _compat_TemplateResponse


# ==============================================================================
# 1. ARTIFACT RESOLUTION & STRICT CLASS VALIDATION
# ==============================================================================
EXPECTED_CARDD_CLASSES = {
    "dent",
    "scratch",
    "crack",
    "glass_shatter",
    "lamp_broken",
    "tire_flat"
}

def normalize_class_name(name: str) -> str:
    """Normalizes class names by lowercasing, trimming, and replacing spaces/hyphens with underscores."""
    if not isinstance(name, str):
        return ""
    return name.strip().lower().replace(" ", "_").replace("-", "_")

def validate_yolo_cardd_classes(names_dict: Dict) -> Tuple[bool, str, Dict[int, str]]:
    """
    Strictly validates that a YOLO model's class dictionary contains EXACTLY
    the six expected CarDD damage classes.
    Rejects any missing, extra, or unexpected classes.
    Do NOT use subset validation.
    Returns (is_valid, message, normalized_mapping).
    """
    if not names_dict or not isinstance(names_dict, dict):
        return False, "Class names mapping is empty or not a dictionary.", {}
    
    normalized_mapping = {int(k): normalize_class_name(v) for k, v in names_dict.items()}
    actual_classes_set = set(normalized_mapping.values())
    
    if actual_classes_set != EXPECTED_CARDD_CLASSES:
        missing = sorted(list(EXPECTED_CARDD_CLASSES - actual_classes_set))
        extra = sorted(list(actual_classes_set - EXPECTED_CARDD_CLASSES))
        reasons = []
        if missing:
            reasons.append(f"Missing expected classes: {missing}")
        if extra:
            reasons.append(f"Unexpected / extra classes: {extra}")
        if len(normalized_mapping) != 6:
            reasons.append(f"Expected exactly 6 classes, got {len(normalized_mapping)}")
        msg = f"Strict CarDD class validation failed: {'; '.join(reasons)}"
        return False, msg, normalized_mapping
    
    if len(normalized_mapping) != 6:
        return False, f"Duplicate class indices: got {len(normalized_mapping)} entries for 6 unique labels.", normalized_mapping

    return True, f"CarDD 6-class defect schema verified: {sorted(list(actual_classes_set))}", normalized_mapping

def compute_sha256(filepath: Path) -> str:
    """Computes SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            sha256.update(chunk)
    return sha256.hexdigest()

def resolve_artifact_paths():
    """Resolves target paths for CatBoost and YOLO models."""
    try:
        from google.colab import drive
        print("[Colab Environment] Mounting Google Drive at /content/drive...")
        drive.mount('/content/drive')
    except ImportError:
        pass
    except Exception as e:
        print(f"[Drive Mount Notice] {e}")

    catboost_candidates = [
        Path("/content/drive/MyDrive/AutoValue_India/Price_Model/catboost_price_model.pkl"),
        Path.cwd() / "models" / "catboost_price_model.pkl",
        Path("models/catboost_price_model.pkl")
    ]
    yolo_candidates = [
        Path("/content/drive/MyDrive/AutoValue_India/CarDD/training_runs/cardd_yolo11s_baseline/weights/best.pt"),
        Path.cwd() / "models" / "best.pt",
        Path("models/best.pt")
    ]

    cb_resolved = None
    for p in catboost_candidates:
        if p.exists() and p.is_file():
            cb_resolved = p.resolve()
            break

    yolo_resolved = None
    for p in yolo_candidates:
        if p.exists() and p.is_file():
            yolo_resolved = p.resolve()
            break

    return cb_resolved, yolo_resolved

CATBOOST_PATH, YOLO_PATH = resolve_artifact_paths()
device = 0 if torch.cuda.is_available() else "cpu"

catboost_model = None
yolo_model = None
yolo_status_message = "Awaiting model verification."

# Load CatBoost
if CATBOOST_PATH and CATBOOST_PATH.exists():
    try:
        loaded_cb = joblib.load(CATBOOST_PATH)
        if hasattr(loaded_cb, "named_steps") and "regressor" in loaded_cb.named_steps:
            catboost_model = loaded_cb
            print(f"[Init] CatBoost Pipeline loaded from {CATBOOST_PATH} (SHA-256: {compute_sha256(CATBOOST_PATH)})")
        else:
            print(f"[Init Warning] {CATBOOST_PATH} is not a valid Pipeline object.")
    except Exception as e:
        print(f"[Init Error] Could not load CatBoost model: {e}")

# Load YOLO with Strict CarDD Class Validation
if YOLO_PATH and YOLO_PATH.exists():
    try:
        loaded_yolo = YOLO(str(YOLO_PATH))
        is_valid, class_msg, norm_names = validate_yolo_cardd_classes(loaded_yolo.names)
        if is_valid:
            yolo_model = loaded_yolo
            yolo_status_message = f"Verified CarDD YOLO11s model active: {class_msg}"
            print(f"[Init] {yolo_status_message}")
        else:
            yolo_model = None
            yolo_status_message = (
                f"INTEGRITY ALERT: {YOLO_PATH} rejected. {class_msg}. "
                f"Silent substitution of generic COCO or non-CarDD models is prohibited."
            )
            print(f"[Init Security Notice] {yolo_status_message}")
    except Exception as e:
        yolo_status_message = f"Error loading YOLO checkpoint: {e}"
        print(f"[Init Error] {yolo_status_message}")
else:
    yolo_status_message = "Original CarDD YOLO11s checkpoint (best.pt) not found at target paths."
    print(f"[Init Notice] {yolo_status_message}")

# ==============================================================================
# 2. VEHICLE SPECIFICATIONS & TABULAR PRICING ENGINE
# ==============================================================================
EXPECTED_FEATURES = [
    "brand", "model", "vehicle_age", "km_driven", "seller_type",
    "fuel_type", "transmission_type", "mileage", "engine", "max_power", "seats"
]

BRANDS = [
    "Maruti", "Hyundai", "Honda", "Toyota", "Ford", "Tata", "Mahindra",
    "Volkswagen", "Renault", "BMW", "Mercedes-Benz", "Audi", "Skoda", "Kia", "MG"
]
SELLER_TYPES = ["Individual", "Dealer", "Trustmark Dealer"]
FUEL_TYPES = ["Petrol", "Diesel", "CNG", "LPG", "Electric"]
TRANSMISSIONS = ["Manual", "Automatic"]

PRESETS = {
    "Maruti Swift 2019 (Budget Hatchback)": {
        "brand": "Maruti", "model": "Swift", "vehicle_age": 5, "km_driven": 45000,
        "seller_type": "Individual", "fuel_type": "Petrol", "transmission_type": "Manual",
        "mileage": 21.0, "engine": 1197, "max_power": 88.5, "seats": 5
    },
    "Hyundai Creta 2021 (Mid SUV)": {
        "brand": "Hyundai", "model": "Creta", "vehicle_age": 3, "km_driven": 28000,
        "seller_type": "Dealer", "fuel_type": "Diesel", "transmission_type": "Automatic",
        "mileage": 18.5, "engine": 1493, "max_power": 113.4, "seats": 5
    },
    "Honda City 2016 (Executive Sedan)": {
        "brand": "Honda", "model": "City", "vehicle_age": 8, "km_driven": 72000,
        "seller_type": "Individual", "fuel_type": "Petrol", "transmission_type": "Manual",
        "mileage": 17.8, "engine": 1497, "max_power": 117.3, "seats": 5
    },
    "Toyota Fortuner 2018 (Luxury 4x4 SUV)": {
        "brand": "Toyota", "model": "Fortuner", "vehicle_age": 6, "km_driven": 85000,
        "seller_type": "Dealer", "fuel_type": "Diesel", "transmission_type": "Automatic",
        "mileage": 14.2, "engine": 2755, "max_power": 174.5, "seats": 7
    }
}

def validate_and_predict_base_price(specs: dict) -> Tuple[float, str]:
    """
    Validates 11 features and produces the intact market price in INR.
    Uses np.expm1() to invert the log1p(selling_price) target.
    No hardcoded performance claims are emitted.
    """
    if catboost_model is None:
        raise RuntimeError("CatBoost price model artifact is not loaded. Please ensure models/catboost_price_model.pkl exists.")

    for feat in EXPECTED_FEATURES:
        if feat not in specs or specs[feat] is None or specs[feat] == "":
            raise ValueError(f"Missing required vehicle specification: '{feat}'.")

    try:
        age = int(specs["vehicle_age"])
        km = int(specs["km_driven"])
        mileage = float(specs["mileage"])
        engine = int(specs["engine"])
        power = float(specs["max_power"])
        seats = int(specs["seats"])
    except (ValueError, TypeError) as te:
        raise ValueError(f"Invalid numerical specification format: {te}")

    if age < 0 or age > 30:
        raise ValueError(f"Vehicle age must be between 0 and 30 years (got {age}).")
    if km <= 0 or km > 1000000:
        raise ValueError(f"KM driven must be positive and <= 1,000,000 (got {km:,}).")
    if mileage <= 0 or mileage > 60:
        raise ValueError(f"Mileage must be between 1 and 60 kmpl (got {mileage}).")
    if engine < 500 or engine > 8000:
        raise ValueError(f"Engine displacement must be between 500 and 8000 cc (got {engine}).")
    if power < 15 or power > 1000:
        raise ValueError(f"Max power must be between 15 and 1000 bhp (got {power}).")
    if seats < 2 or seats > 14:
        raise ValueError(f"Seating capacity must be between 2 and 14 (got {seats}).")

    df_in = pd.DataFrame([{
        "brand": str(specs["brand"]).strip(),
        "model": str(specs["model"]).strip(),
        "vehicle_age": age,
        "km_driven": km,
        "seller_type": str(specs["seller_type"]).strip(),
        "fuel_type": str(specs["fuel_type"]).strip(),
        "transmission_type": str(specs["transmission_type"]).strip(),
        "mileage": mileage,
        "engine": engine,
        "max_power": power,
        "seats": seats
    }])

    predicted_log = catboost_model.predict(df_in)[0]
    predicted_inr = float(np.expm1(predicted_log))

    summary_md = (
        f"### ₹ {predicted_inr:,.2f}\n"
        f"**Model:** CatBoost Regressor Pipeline (`ColumnTransformer` + `CatBoostRegressor`)\n"
        f"**Target Scaling:** Model trained on $\\ln(1 + \\text{{selling\\_price}})$; inverted via `np.expm1()`\n\n"
        f"**Evaluated Vehicle:** {specs['brand']} {specs['model']} ({age} yrs, {km:,} km, {specs['fuel_type']}, {specs['transmission_type']})\n"
        f"*Note: Represents statistical market baseline in intact, undamaged condition.*"
    )
    return predicted_inr, summary_md

# Compatibility aliases
predict_undamaged_base_price = validate_and_predict_base_price
predict_catboost_price = validate_and_predict_base_price

# ==============================================================================
# 3. TRACEABLE REPAIR REFERENCE CATALOG & TIER 3 GOVERNANCE
# ==============================================================================
REPAIR_REFERENCE_CATALOG = {
    "scratch": {
        "component": "Vehicle Outer Paint & Clear Coat",
        "source": None, "date": None, "location": None, "cost_range_inr": None,
        "status": "Repair estimate unavailable"
    },
    "dent": {
        "component": "Sheet Metal Outer Panel Skin",
        "source": None, "date": None, "location": None, "cost_range_inr": None,
        "status": "Repair estimate unavailable"
    },
    "crack": {
        "component": "Fiberglass / Bumper / Structural Assembly",
        "source": None, "date": None, "location": None, "cost_range_inr": None,
        "status": "Repair estimate unavailable"
    },
    "glass_shatter": {
        "component": "Automotive Safety Laminated Glass",
        "source": None, "date": None, "location": None, "cost_range_inr": None,
        "status": "Repair estimate unavailable"
    },
    "lamp_broken": {
        "component": "Headlamp / Taillamp Cluster Housing",
        "source": None, "date": None, "location": None, "cost_range_inr": None,
        "status": "Repair estimate unavailable"
    },
    "tire_flat": {
        "component": "Radial Tire & Wheel Assembly",
        "source": None, "date": None, "location": None, "cost_range_inr": None,
        "status": "Repair estimate unavailable"
    }
}

def calculate_indicative_repair_adjusted_range(base_price_inr: float, confirmed_defects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculates indicative repair-cost-adjusted price range strictly from traceable data."""
    if not confirmed_defects:
        return {
            "status": "No Defect Deductions",
            "min_adjusted_price": base_price_inr,
            "max_adjusted_price": base_price_inr,
            "total_repair_range": "₹ 0",
            "details": "No confirmed physical defects selected for deduction.",
            "markdown": (
                f"### ₹ {base_price_inr:,.2f}\n"
                f"**Status:** No Defect Deductions Applied\n"
                f"**Details:** Zero confirmed physical defects selected. Valuation matches undamaged market baseline."
            )
        }

    total_min = 0
    total_max = 0
    missing_sources = []
    breakdown = []

    for d in confirmed_defects:
        cls_name = normalize_class_name(d.get("class_name", ""))
        entry = REPAIR_REFERENCE_CATALOG.get(cls_name)

        if not entry or entry.get("cost_range_inr") is None:
            missing_sources.append(cls_name)
        else:
            c_min, c_max = entry["cost_range_inr"]
            total_min += c_min
            total_max += c_max
            breakdown.append({
                "class": cls_name,
                "component": entry["component"],
                "range": f"₹ {c_min:,} - ₹ {c_max:,}",
                "source": entry["source"],
                "date": entry["date"]
            })

    if missing_sources:
        unique_missing = sorted(list(set(missing_sources)))
        return {
            "status": "Repair estimate unavailable",
            "min_adjusted_price": None,
            "max_adjusted_price": None,
            "details": f"Traceable repair cost documentation unavailable for: {unique_missing}.",
            "markdown": (
                f"### Status: Repair Estimate Unavailable\n\n"
                f"**Unverified Defect Categories:** `{', '.join(unique_missing)}`\n\n"
                f"**Methodological Governance Notice:** In strict compliance with AutoValue research standards, "
                f"no arbitrary repair costs or speculative depreciation percentages are fabricated. "
                f"An indicative repair-cost-adjusted price range cannot be computed without verified, "
                f"empirically documented workshop rate cards."
            )
        }

    min_adjusted = max(0.10 * base_price_inr, base_price_inr - total_max)
    max_adjusted = max(0.10 * base_price_inr, base_price_inr - total_min)

    return {
        "status": "Calculated from Verified Sources",
        "min_adjusted_price": min_adjusted,
        "max_adjusted_price": max_adjusted,
        "total_repair_range": f"₹ {total_min:,} - ₹ {total_max:,}",
        "breakdown": breakdown,
        "markdown": (
            f"### ₹ {min_adjusted:,.2f} – ₹ {max_adjusted:,.2f}\n"
            f"**Verified Total Repair Cost Offset:** ₹ {total_min:,} – ₹ {total_max:,}\n\n"
            f"**Governing Principle:** Repair costs represent raw physical restoration expenses and are not "
            f"automatically equivalent to market resale depreciation."
        )
    }

# ==============================================================================
# 4. MULTI-IMAGE PERCEPTION & TRANSPARENT DUPLICATE MATCHING ENGINE
# ==============================================================================
COLOR_PALETTE = {
    "dent": "#E63946",
    "scratch": "#F4A261",
    "crack": "#E76F51",
    "glass_shatter": "#457B9D",
    "lamp_broken": "#2A9D8F",
    "tire_flat": "#9D4EDD"
}

def compute_iou(box1: List[float], box2: List[float]) -> float:
    """Computes IoU between two bounding boxes [x1, y1, x2, y2]."""
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])

    inter_w = max(0.0, x2 - x1)
    inter_h = max(0.0, y2 - y1)
    inter_area = inter_w * inter_h

    area1 = max(0.0, (box1[2] - box1[0])) * max(0.0, (box1[3] - box1[1]))
    area2 = max(0.0, (box2[2] - box2[0])) * max(0.0, (box2[3] - box2[1]))
    union_area = area1 + area2 - inter_area

    if union_area <= 0:
        return 0.0
    return float(inter_area / union_area)

def find_duplicate_candidates(detections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Identifies transparent cross-image and intra-image duplicate candidate detections.
    Does NOT automatically delete any detection. Annotates each detection with:
    - is_duplicate_candidate: bool
    - duplicate_of: detection_id or None
    - duplicate_reason: str or None
    - review_recommendation: 'Confirm' or 'Review Duplicate'
    """
    if not detections:
        return []

    annotated = [dict(d) for d in detections]
    for d in annotated:
        d.setdefault("is_duplicate_candidate", False)
        d.setdefault("duplicate_of", None)
        d.setdefault("duplicate_reason", None)
        d.setdefault("review_recommendation", "Confirm (Unique Defect)")

    n = len(annotated)
    for i in range(n):
        det_a = annotated[i]
        cls_a = normalize_class_name(det_a.get("class_name", ""))
        img_idx_a = det_a.get("image_idx", 0)
        box_a = det_a.get("bbox", [0, 0, 0, 0])
        conf_a = det_a.get("confidence", 0.0)

        for j in range(i + 1, n):
            det_b = annotated[j]
            cls_b = normalize_class_name(det_b.get("class_name", ""))
            img_idx_b = det_b.get("image_idx", 0)
            box_b = det_b.get("bbox", [0, 0, 0, 0])
            conf_b = det_b.get("confidence", 0.0)

            # Rule 1: Exact Class Agreement required
            if cls_a != cls_b:
                continue

            # Case A: Intra-image redundant overlap
            if img_idx_a == img_idx_b:
                iou = compute_iou(box_a, box_b)
                if iou >= 0.35:
                    primary, dup = (det_a, det_b) if conf_a >= conf_b else (det_b, det_a)
                    if not dup.get("is_duplicate_candidate"):
                        dup["is_duplicate_candidate"] = True
                        dup["duplicate_of"] = primary["detection_id"]
                        dup["duplicate_reason"] = f"Intra-image overlap (IoU = {iou:.2f}) with {primary['detection_id']}"
                        dup["review_recommendation"] = f"Suspected Overlap (Keep {primary['detection_id']})"
                continue

            # Case B: Cross-image multi-view duplicate candidate
            w_a = max(1.0, box_a[2] - box_a[0])
            h_a = max(1.0, box_a[3] - box_a[1])
            aspect_a = w_a / h_a

            w_b = max(1.0, box_b[2] - box_b[0])
            h_b = max(1.0, box_b[3] - box_b[1])
            aspect_b = w_b / h_b

            aspect_ratio_diff = abs(aspect_a - aspect_b) / max(aspect_a, aspect_b)
            area_a = w_a * h_a
            area_b = w_b * h_b
            area_ratio = min(area_a, area_b) / max(area_a, area_b)

            if aspect_ratio_diff < 0.40 and area_ratio > 0.20:
                primary, dup = (det_a, det_b) if conf_a >= conf_b else (det_b, det_a)
                if not dup.get("is_duplicate_candidate"):
                    dup["is_duplicate_candidate"] = True
                    dup["duplicate_of"] = primary["detection_id"]
                    dup["duplicate_reason"] = (
                        f"Cross-image class match '{cls_a}' with {primary['detection_id']} "
                        f"({primary['image_source']}) with compatible defect geometry (aspect diff={aspect_ratio_diff:.1%})"
                    )
                    dup["review_recommendation"] = f"Candidate Duplicate View of {primary['detection_id']}"

    return annotated

def run_yolo_perception(images: List[Any], conf_threshold: float = 0.25) -> Tuple[List[Image.Image], List[Dict[str, Any]], str]:
    """Runs YOLO on each provided image. Returns annotated images, raw detection logs, and diagnostic message."""
    if not images:
        return [], [], "No images provided for visual inspection."
    if yolo_model is None:
        return [], [], f"Perception unavailable: {yolo_status_message}"

    annotated_images = []
    raw_detections = []
    det_counter = 1

    for idx, item in enumerate(images):
        if item is None:
            continue

        if isinstance(item, (str, Path)):
            pil_img = Image.open(item).convert("RGB")
        elif isinstance(item, Image.Image):
            pil_img = item.convert("RGB")
        elif isinstance(item, dict) and "name" in item:
            pil_img = Image.open(item["name"]).convert("RGB")
        else:
            pil_img = Image.fromarray(item).convert("RGB")

        results = yolo_model.predict(pil_img, conf=conf_threshold, device=device, verbose=False)[0]
        draw = ImageDraw.Draw(pil_img)
        img_label = f"Image #{idx + 1}"

        boxes = results.boxes
        for box in boxes:
            cls_id = int(box.cls[0].item())
            cls_raw = yolo_model.names.get(cls_id, f"class_{cls_id}")
            cls_name = normalize_class_name(cls_raw)
            conf = float(box.conf[0].item())
            x1, y1, x2, y2 = box.xyxy[0].tolist()

            color = COLOR_PALETTE.get(cls_name, "#E63946")
            draw.rectangle([x1, y1, x2, y2], outline=color, width=3)
            label_text = f"#{det_counter} {cls_name} {conf*100:.1f}%"
            draw.text((x1 + 4, max(0, y1 - 15)), label_text, fill=color)

            raw_detections.append({
                "detection_id": f"DET-{det_counter:03d}",
                "image_source": img_label,
                "image_idx": idx,
                "class_id": cls_id,
                "class_name": cls_name,
                "confidence": conf,
                "confidence_str": f"{conf * 100:.1f}%",
                "bbox": [int(x1), int(y1), int(x2), int(y2)],
                "bbox_str": f"[{int(x1)}, {int(y1)}, {int(x2)}, {int(y2)}]",
                "status": "Pending Review"
            })
            det_counter += 1

        annotated_images.append(pil_img)

    # Run transparent duplicate identification
    annotated_detections = find_duplicate_candidates(raw_detections)
    diag_msg = f"Perception executed on {len(annotated_images)} image(s). Identified {len(annotated_detections)} candidate defect(s)."
    return annotated_images, annotated_detections, diag_msg

# ==============================================================================
# 5. GEMINI AI EXPLANATION ASSISTANT (GOOGLE GENAI SDK INTEGRATION)
# ==============================================================================
def get_gemini_api_key() -> str:
    """Safely retrieves Gemini API key from Colab userdata or os.environ.
    Never hardcodes, logs, or exposes the key.
    """
    try:
        from google.colab import userdata
        return userdata.get("GEMINI_API_KEY")
    except Exception:
        return os.environ.get("GEMINI_API_KEY")

# Alias for backwards compatibility
get_xai_key = get_gemini_api_key

def generate_gemini_narrative(specs: dict, base_price: float, raw_dets: List[dict], confirmed: List[dict], indicative_res: dict) -> str:
    """Generates an objective markdown appraisal report using Google Gen AI SDK (Gemini)."""
    key = get_gemini_api_key()
    if not key:
        return (
            "### Gemini AI Inspection Report (Standby)\n\n"
            "**Status:** `GEMINI_API_KEY` is not configured.\n\n"
            "**To activate AI narrative explanations:**\n"
            "- In Google Colab: Open **Secrets (🔑)** on the left sidebar, add secret `GEMINI_API_KEY`, and enable notebook access.\n"
            "- In Local Environment: Set environment variable `export GEMINI_API_KEY=\"your-key\"`.\n\n"
            "*Core CatBoost valuation and YOLO perception remain 100% operational without Gemini.*"
        )

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)

        payload = {
            "task": "Explain the objective results of AutoValue machine learning models without inventing figures.",
            "vehicle": specs,
            "catboost_base_price_inr": f"₹ {base_price:,.2f}" if base_price else "Unavailable",
            "yolo_raw_detections": [
                f"{d['detection_id']}: {d['class_name']} ({d['confidence_str']}) in {d['image_source']} "
                f"[Duplicate Candidate: {d.get('is_duplicate_candidate')}]" for d in raw_dets
            ],
            "confirmed_defects": [f"{d['detection_id']}: {d['class_name']}" for d in confirmed],
            "indicative_valuation_status": indicative_res.get("status"),
            "indicative_details": indicative_res.get("details"),
            "min_adjusted_price": indicative_res.get("min_adjusted_price"),
            "max_adjusted_price": indicative_res.get("max_adjusted_price")
        }

        system_prompt = (
            "You are AutoValue Expert Auditor, an impartial automotive AI assessment engine. "
            "You are provided with verified outputs from a CatBoost tabular model and a YOLO11s computer vision model. "
            "STRICT RULES: "
            "1. Explain ONLY the verified objective data in the payload. "
            "2. NEVER invent or fabricate unlisted repair costs, vehicle damage, defects, depreciation percentages, or mechanical failures. "
            "3. NEVER alter, override, or recalculate CatBoost predicted market valuations. "
            "4. Maintain strict separation between base undamaged market price, visual perception defects, and indicative reference repair deductions. "
            "5. Format your report cleanly with Markdown sections: "
            "- Executive Valuation Summary\n"
            "- Visual Perception & Damage Assessment\n"
            "- Repair & Depreciation Advisory\n"
            "- Impartial Buyer & Seller Recommendations"
        )

        def resolve_model(client_inst):
            env_override = os.environ.get("GEMINI_MODEL_ID")
            if env_override:
                return env_override
            candidates = ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.5-flash", "gemini-1.5-flash-latest"]
            try:
                available = [getattr(m, "name", str(m)).replace("models/", "") for m in client_inst.models.list()]
                for c in candidates:
                    if c in available:
                        return c
                for name in available:
                    if "flash" in name.lower() and "preview" not in name.lower():
                        return name
            except Exception:
                pass
            return "gemini-2.0-flash"

        model_id = resolve_model(client)
        try:
            resp = client.models.generate_content(
                model=model_id,
                contents=json.dumps(payload, indent=2),
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.2
                )
            )
        except Exception as call_err:
            if "404" in str(call_err) and model_id != "gemini-1.5-flash":
                model_id = "gemini-1.5-flash"
                resp = client.models.generate_content(
                    model=model_id,
                    contents=json.dumps(payload, indent=2),
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.2
                    )
                )
            else:
                raise call_err
        if resp and resp.text:
            return resp.text
        return "### Gemini AI Inspection Report Notice\nGemini API returned an empty response. Core valuation remains unaffected."
    except Exception as e:
        err_str = str(e)
        if key and key in err_str:
            err_str = err_str.replace(key, "[REDACTED]")
        return f"### Gemini AI Assistant Notice\nGemini API request encountered an issue: `{err_str}`.\nCore valuation remains unaffected."

# Preserve exact function signature and existing name for seamless backwards compatibility
generate_grok_narrative = generate_gemini_narrative
generate_grok_explanation = generate_gemini_narrative

# ==============================================================================
# 6. GRADIO INTERFACE CONSTRUCTION
# ==============================================================================
def create_autovalue_demo():
    """Builds and wires the full interactive AutoValue Gradio application."""
    with gr.Blocks(title="AutoValue: AI Vehicle Valuation & Damage Assessment") as demo:
        raw_detections_state = gr.State([])
        annotated_images_state = gr.State([])
        base_price_state = gr.State(None)

        gr.Markdown(
            "# 🚗 AutoValue: Multimodal AI Used-Car Valuation & Damage Perception\n"
            "**Academic Capstone Research Project** | *Dual-Model Architecture: CarDD YOLO11s + CatBoost Regressor*\n\n"
            "---"
        )

        # Preset bar & Reset
        with gr.Row():
            preset_picker = gr.Dropdown(
                label="⚡ Quick Load Vehicle Specification Preset",
                choices=list(PRESETS.keys()),
                value=list(PRESETS.keys())[0],
                scale=4
            )
            reset_btn = gr.Button("🔄 Reset Session / Clear All Data", variant="secondary", scale=1)

        with gr.Row():
            # LEFT COLUMN: Inputs & Controls
            with gr.Column(scale=5):
                gr.Markdown("### 1. Vehicle Specifications (11 Features)")
                with gr.Row():
                    brand_in = gr.Dropdown(BRANDS, label="Brand", value="Maruti")
                    model_in = gr.Textbox(label="Model", value="Swift")
                with gr.Row():
                    age_in = gr.Slider(0, 25, value=5, step=1, label="Vehicle Age (Years)")
                    km_in = gr.Number(value=45000, label="Kilometres Driven")
                with gr.Row():
                    seller_in = gr.Dropdown(SELLER_TYPES, label="Seller Type", value="Individual")
                    fuel_in = gr.Dropdown(FUEL_TYPES, label="Fuel Type", value="Petrol")
                    trans_in = gr.Dropdown(TRANSMISSIONS, label="Transmission", value="Manual")
                with gr.Row():
                    mileage_in = gr.Number(value=21.0, label="Mileage (kmpl)")
                    engine_in = gr.Number(value=1197, label="Engine Displacement (cc)")
                    power_in = gr.Number(value=88.5, label="Max Power (bhp)")
                    seats_in = gr.Slider(2, 10, value=5, step=1, label="Seats")

                gr.Markdown("### 2. Multi-Image Visual Perception (CarDD YOLO11s)")
                image_upload = gr.File(
                    file_count="multiple",
                    file_types=["image"],
                    label="Upload Vehicle Images (Front, Rear, Sides, Damage Close-ups)"
                )
                conf_slider = gr.Slider(0.10, 0.90, value=0.25, step=0.05, label="YOLO Detection Confidence Threshold")
                inspect_btn = gr.Button("🔍 1. Run Visual Damage Inspection", variant="primary")

                gr.Markdown("### 3. Human-in-the-Loop Defect Review & Duplicate Resolution")
                gr.Markdown(
                    "*Review identified defects below. Candidate duplicate views are explicitly flagged with ⚠️. "
                    "Unchecked items are treated as rejected false positives or redundant views.*"
                )
                defect_checkboxes = gr.CheckboxGroup(
                    label="Detected Defects Review List",
                    choices=[],
                    value=[],
                    interactive=True
                )
                with gr.Row():
                    select_all_btn = gr.Button("Select All", size="sm")
                    resolve_dups_btn = gr.Button("Resolve Duplicates (Keep Primaries Only)", size="sm", variant="secondary")
                    reject_all_btn = gr.Button("Reject All (False Positives)", size="sm")

                appraise_btn = gr.Button("🚀 2. Calculate Comprehensive Multi-Tier Valuation", variant="primary", size="lg")

            # RIGHT COLUMN: Separated Outputs (3 Tiers)
            with gr.Column(scale=7):
                gr.Markdown("### Visual Perception Gallery")
                gallery_out = gr.Gallery(label="Annotated Photographs (Bounding Boxes)", columns=2, height="auto")

                gr.Markdown("---")
                gr.Markdown("### Tier 1: Intact Base Market Valuation (CatBoost Regressor)")
                tier1_out = gr.Markdown("Awaiting vehicle specification evaluation...")

                gr.Markdown("---")
                gr.Markdown("### Tier 2: Visual Defect Perception Log & Duplicate Review")
                tier2_out = gr.Markdown("Awaiting visual damage inspection...")

                gr.Markdown("---")
                gr.Markdown("### Tier 3: Indicative Repair-Cost-Adjusted Price Range")
                tier3_out = gr.Markdown("Awaiting valuation calculation...")

                gr.Markdown("---")
                gr.Markdown("### Gemini AI Inspection & Narrative Audit Report")
                gemini_out = gr.Markdown("Awaiting appraisal generation...")
                grok_out = gemini_out

        # EVENT HANDLERS
        def load_preset(name):
            p = PRESETS.get(name, PRESETS[list(PRESETS.keys())[0]])
            return (
                p["brand"], p["model"], p["vehicle_age"], p["km_driven"],
                p["seller_type"], p["fuel_type"], p["transmission_type"],
                p["mileage"], p["engine"], p["max_power"], p["seats"]
            )

        preset_picker.change(
            fn=load_preset,
            inputs=[preset_picker],
            outputs=[brand_in, model_in, age_in, km_in, seller_in, fuel_in, trans_in, mileage_in, engine_in, power_in, seats_in],
        )

        def handle_inspection(files, conf_val):
            if not files:
                return [], [], gr.update(choices=[], value=[]), "No images uploaded for visual inspection."

            ann_imgs, raw_dets, diag_msg = run_yolo_perception(files, conf_threshold=conf_val)

            choices = []
            default_selected = []
            for d in raw_dets:
                flag = ""
                if d.get("is_duplicate_candidate"):
                    flag = f" [⚠️ POTENTIAL DUPLICATE of {d.get('duplicate_of')}]"
                lbl = f"[{d['detection_id']}] {d['class_name']} ({d['confidence_str']}) in {d['image_source']} at {d['bbox_str']}{flag}"
                choices.append(lbl)
                if not d.get("is_duplicate_candidate"):
                    default_selected.append(lbl)

            if raw_dets:
                table_lines = [
                    "| Detection ID | Image Source | Defect Class | Confidence | Bounding Box | Duplicate Analysis | Review Status |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
                ]
                for d in raw_dets:
                    dup_info = f"⚠️ Candidate Dup of {d['duplicate_of']}" if d.get("is_duplicate_candidate") else "Unique Primary"
                    table_lines.append(
                        f"| {d['detection_id']} | {d['image_source']} | `{d['class_name']}` | {d['confidence_str']} | `{d['bbox_str']}` | {dup_info} | Pending Review |"
                    )
                table_md = "\n".join(table_lines) + f"\n\n*{diag_msg}*"
            else:
                table_md = f"No visual defects detected above confidence threshold ({conf_val:.2f}).\n\n*{diag_msg}*"

            return ann_imgs, raw_dets, gr.update(choices=choices, value=default_selected), table_md

        inspect_btn.click(
            fn=handle_inspection,
            inputs=[image_upload, conf_slider],
            outputs=[gallery_out, raw_detections_state, defect_checkboxes, tier2_out],
        )

        def select_all_defects(raw_dets):
            if not raw_dets:
                return gr.update(value=[])
            choices = []
            for d in raw_dets:
                flag = f" [⚠️ POTENTIAL DUPLICATE of {d.get('duplicate_of')}]" if d.get("is_duplicate_candidate") else ""
                bbox_disp = d.get("bbox_str", d.get("bbox_coordinates", str(d.get("bbox", ""))))
                choices.append(f"[{d['detection_id']}] {d['class_name']} ({d['confidence_str']}) in {d['image_source']} at {bbox_disp}{flag}")
            return gr.update(value=choices)

        select_all_btn.click(
            fn=select_all_defects,
            inputs=[raw_detections_state],
            outputs=[defect_checkboxes],
        )

        def resolve_duplicates(raw_dets):
            if not raw_dets:
                return gr.update(value=[])
            primaries = []
            for d in raw_dets:
                if not d.get("is_duplicate_candidate"):
                    bbox_disp = d.get("bbox_str", d.get("bbox_coordinates", str(d.get("bbox", ""))))
                    primaries.append(f"[{d['detection_id']}] {d['class_name']} ({d['confidence_str']}) in {d['image_source']} at {bbox_disp}")
            return gr.update(value=primaries)

        resolve_dups_btn.click(
            fn=resolve_duplicates,
            inputs=[raw_detections_state],
            outputs=[defect_checkboxes],
        )

        def reject_all_defects():
            return gr.update(value=[])

        reject_all_btn.click(
            fn=reject_all_defects,
            inputs=[],
            outputs=[defect_checkboxes],
        )

        def handle_full_appraisal(brand, model, age, km, seller, fuel, trans, mileage, engine, power, seats, raw_dets, selected_defect_labels):
            specs = {
                "brand": brand, "model": model, "vehicle_age": age, "km_driven": km,
                "seller_type": seller, "fuel_type": fuel, "transmission_type": trans,
                "mileage": mileage, "engine": engine, "max_power": power, "seats": seats
            }

            # 1. Tier 1 Base Valuation
            try:
                base_price, tier1_md = validate_and_predict_base_price(specs)
            except Exception as e:
                base_price = None
                tier1_md = f"**Base Valuation Error:** {str(e)}"

            # 2. Extract confirmed defects
            confirmed_defects = []
            if raw_dets and selected_defect_labels:
                confirmed_ids = set()
                for lbl in selected_defect_labels:
                    if lbl.startswith("[") and "]" in lbl:
                        det_id = lbl[1:lbl.index("]")]
                        confirmed_ids.add(det_id)
                for d in raw_dets:
                    if d["detection_id"] in confirmed_ids:
                        confirmed_defects.append(dict(d, status="Confirmed"))

            # 3. Tier 2 Perception Log Table Update
            if raw_dets:
                confirmed_id_set = set(d["detection_id"] for d in confirmed_defects)
                table_lines = [
                    "| Detection ID | Image Source | Defect Class | Confidence | Bounding Box | Duplicate Analysis | Final Review Status |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
                ]
                for d in raw_dets:
                    dup_info = f"⚠️ Candidate Dup of {d['duplicate_of']}" if d.get("is_duplicate_candidate") else "Unique Primary"
                    if d["detection_id"] in confirmed_id_set:
                        status_str = "**Confirmed Defect**"
                    elif d.get("is_duplicate_candidate"):
                        status_str = f"*Rejected (Duplicate View of {d.get('duplicate_of')})*"
                    else:
                        status_str = "*Rejected (False Positive)*"

                    table_lines.append(
                        f"| {d['detection_id']} | {d['image_source']} | `{d['class_name']}` | {d['confidence_str']} | `{d['bbox_str']}` | {dup_info} | {status_str} |"
                    )
                tier2_md = "\n".join(table_lines)
            else:
                tier2_md = "No visual defects detected on vehicle."

            # 4. Tier 3 Indicative Repair Offset
            if base_price is not None:
                tier3_res = calculate_indicative_repair_adjusted_range(base_price, confirmed_defects)
                tier3_md = tier3_res["markdown"]
            else:
                tier3_res = {"status": "Base price unavailable"}
                tier3_md = "Cannot determine indicative range without base undamaged valuation."

            # 5. Gemini AI Inspection Report
            gemini_md = generate_gemini_narrative(specs, base_price, raw_dets, confirmed_defects, tier3_res)

            return tier1_md, tier2_md, tier3_md, gemini_md

        appraise_btn.click(
            fn=handle_full_appraisal,
            inputs=[
                brand_in, model_in, age_in, km_in, seller_in, fuel_in, trans_in,
                mileage_in, engine_in, power_in, seats_in,
                raw_detections_state, defect_checkboxes
            ],
            outputs=[tier1_out, tier2_out, tier3_out, grok_out],
        )

        def handle_reset():
            default_preset = PRESETS[list(PRESETS.keys())[0]]
            return (
                # Inputs
                default_preset["brand"], default_preset["model"], default_preset["vehicle_age"], default_preset["km_driven"],
                default_preset["seller_type"], default_preset["fuel_type"], default_preset["transmission_type"],
                default_preset["mileage"], default_preset["engine"], default_preset["max_power"], default_preset["seats"],
                None, 0.25, gr.update(choices=[], value=[]),
                # States
                [], [], None,
                # Outputs
                [], "Awaiting vehicle specification evaluation...", "Awaiting visual damage inspection...",
                "Awaiting valuation calculation...", "Awaiting appraisal generation..."
            )

        reset_btn.click(
            fn=handle_reset,
            inputs=[],
            outputs=[
                brand_in, model_in, age_in, km_in, seller_in, fuel_in, trans_in,
                mileage_in, engine_in, power_in, seats_in,
                image_upload, conf_slider, defect_checkboxes,
                raw_detections_state, annotated_images_state, base_price_state,
                gallery_out, tier1_out, tier2_out, tier3_out, grok_out
            ],
        )

    return demo

if __name__ == "__main__":
    demo = create_autovalue_demo()
    print("Launching AutoValue Gradio Interface...")
    import inspect
    launch_kwargs = {
        "server_name": "127.0.0.1",
        "server_port": 7860,
        "share": False,
        "inbrowser": False
    }
    launch_params = inspect.signature(demo.launch).parameters
    if "theme" in launch_params:
        launch_kwargs["theme"] = gr.themes.Soft()
    elif hasattr(demo, "theme") and getattr(demo, "theme", None) is None:
        try:
            demo.theme = gr.themes.Soft()
        except Exception:
            pass
    if "show_api" in launch_params:
        launch_kwargs["show_api"] = False
    elif "footer_links" in launch_params:
        launch_kwargs["footer_links"] = []
    demo.launch(**launch_kwargs)
