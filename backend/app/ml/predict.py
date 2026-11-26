"""Inference service for KrishiJal ML Irrigation Prediction.

Supports:
1. Direct multi-feature inference (Need, Confidence, Predicted Volume in Liters).
2. Authenticated field telemetry lookups with farmer data isolation.
3. Feature engineering integration (ETc, VPD, historical usage).
4. Time-slotted schedule generation per field.
"""
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import pandas as pd
from sqlalchemy.orm import Session

from app.ml.dataset_loader import (
    FEATURE_COLUMNS,
    NUMERICAL_FEATURES,
    CATEGORICAL_FEATURES,
)
from app.ml.train_model import (
    MODEL_SAVE_PATH,
    VOLUME_MODEL_SAVE_PATH,
    METADATA_SAVE_PATH,
    train_and_select_best_model,
)
from app.ml.feature_engineering import (
    engineer_features_for_field,
    calculate_water_deficit_volume,
)
from app.ml.schedule_optimizer import optimize_irrigation_schedule
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.sensor import SensorReading
from app.models.weather import WeatherData

logger = logging.getLogger(__name__)

_PIPELINE = None
_VOLUME_PIPELINE = None


def get_model_pipeline():
    """Returns the cached Scikit-learn Classifier Pipeline."""
    global _PIPELINE
    if _PIPELINE is not None:
        return _PIPELINE

    if not MODEL_SAVE_PATH.exists():
        logger.info("Model not found on disk. Initiating training...")
        train_and_select_best_model()

    _PIPELINE = joblib.load(MODEL_SAVE_PATH)
    return _PIPELINE


def get_volume_pipeline():
    """Returns the cached Scikit-learn Volume Regressor Pipeline."""
    global _VOLUME_PIPELINE
    if _VOLUME_PIPELINE is not None:
        return _VOLUME_PIPELINE

    if VOLUME_MODEL_SAVE_PATH.exists():
        try:
            _VOLUME_PIPELINE = joblib.load(VOLUME_MODEL_SAVE_PATH)
            return _VOLUME_PIPELINE
        except Exception:
            pass
    return None


def get_model_metadata() -> Dict[str, Any]:
    """Reads saved model performance metadata from JSON."""
    if not METADATA_SAVE_PATH.exists():
        return {
            "status": "not_trained",
            "message": "Model has not been trained yet.",
        }
    with open(METADATA_SAVE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def explain_prediction(
    features: Dict[str, Any],
    prediction: int,
    confidence_pct: float,
    volume_liters: float,
) -> Dict[str, Any]:
    """Generates human-interpretable agronomic reasoning for the ML prediction."""
    moisture = float(features.get("soil_moisture_pct", 0.0))
    crop = str(features.get("crop_type", "Crop"))
    stage = str(features.get("crop_growth_stage", "Vegetative"))
    rain_prob = float(features.get("weather_rainfall_prob_pct", 0.0))
    air_temp = float(features.get("air_temperature_c", 28.0))

    reasons = []
    if prediction == 1:
        reasons.append(f"Soil moisture at {moisture:.1f}% indicates significant root-zone moisture depletion for {crop}.")
        if rain_prob < 30.0:
            reasons.append(f"Precipitation probability is negligible ({rain_prob:.0f}%), requiring artificial irrigation.")
        elif rain_prob < 50.0:
            reasons.append(f"Precipitation probability is only {rain_prob:.0f}%, insufficient to replenish soil water reserves.")
        if any(s in stage.lower() for s in ["flower", "bloom", "fruit", "grain", "yield", "pod"]):
            reasons.append(f"Crop is currently in the critical {stage} phase, where water stress directly impacts final yield.")
        action = f"Apply ~{volume_liters:,.0f} Liters of precision irrigation to restore soil moisture to optimal field capacity."
    else:
        if rain_prob >= 50.0:
            reasons.append(f"Rainfall forecast indicates imminent precipitation ({rain_prob:.0f}% probability); irrigation paused to prevent waterlogging.")
        else:
            reasons.append(f"Current soil moisture ({moisture:.1f}%) is well within the healthy field capacity for {crop}.")
        if air_temp > 35.0:
            reasons.append(f"High ambient temperature ({air_temp:.1f}°C) observed; continued sensor monitoring recommended.")
        action = f"Maintain current irrigation schedule; no supplemental watering required today."

    return {
        "summary": "Irrigation Required" if prediction == 1 else "No Irrigation Needed",
        "action": action,
        "key_factors": reasons,
    }


def predict_from_features(
    feature_dict: Dict[str, Any],
) -> Dict[str, Any]:
    """Runs ML model inference on an input feature dictionary.
    Returns prediction (0/1), label, confidence, recommended volume in Liters, and agronomic explanation.
    """
    pipeline = get_model_pipeline()
    vol_pipeline = get_volume_pipeline()

    # Build 1-row DataFrame conforming strictly to FEATURE_COLUMNS
    row = {}
    for col in NUMERICAL_FEATURES:
        val = feature_dict.get(col, 0.0)
        try:
            row[col] = float(val) if val is not None else 0.0
        except (ValueError, TypeError):
            row[col] = 0.0

    for col in CATEGORICAL_FEATURES:
        val = feature_dict.get(col, "Unknown")
        row[col] = str(val).strip() if val else "Unknown"

    df_input = pd.DataFrame([row])[FEATURE_COLUMNS]

    # 1. Classification (Need: 0/1)
    pred = int(pipeline.predict(df_input)[0])

    try:
        proba = pipeline.predict_proba(df_input)[0]
        prob_0 = round(float(proba[0]), 4)
        prob_1 = round(float(proba[1]), 4)
        confidence = round(float(prob_1 if pred == 1 else prob_0) * 100.0, 1)
    except Exception:
        prob_0 = 1.0 if pred == 0 else 0.0
        prob_1 = 1.0 if pred == 1 else 0.0
        confidence = 95.0

    # 2. Volume Regression (Liters)
    if pred == 1:
        if vol_pipeline is not None:
            try:
                predicted_vol = float(vol_pipeline.predict(df_input)[0])
                predicted_vol = max(200.0, predicted_vol)
            except Exception:
                _, predicted_vol = calculate_water_deficit_volume(
                    field_area_acres=float(feature_dict.get("field_area_acres", 3.0)),
                    current_moisture_pct=float(feature_dict.get("soil_moisture_pct", 30.0)),
                    soil_type=str(feature_dict.get("soil_type", "Loamy")),
                    crop_name=str(feature_dict.get("crop_type", "Crop")),
                )
        else:
            _, predicted_vol = calculate_water_deficit_volume(
                field_area_acres=float(feature_dict.get("field_area_acres", 3.0)),
                current_moisture_pct=float(feature_dict.get("soil_moisture_pct", 30.0)),
                soil_type=str(feature_dict.get("soil_type", "Loamy")),
                crop_name=str(feature_dict.get("crop_type", "Crop")),
            )
    else:
        predicted_vol = 0.0

    explanation = explain_prediction(row, pred, confidence, predicted_vol)

    return {
        "prediction": pred,
        "label": "Irrigation Required" if pred == 1 else "No Irrigation Needed",
        "confidence_pct": confidence,
        "recommended_volume_liters": round(predicted_vol, 0),
        "probabilities": {
            "no_irrigation": prob_0,
            "requires_irrigation": prob_1,
        },
        "explanation": explanation,
        "input_features": row,
        "model_used": get_model_metadata().get("best_model", "RandomForest"),
    }


def predict_for_field(
    db: Session,
    field_id: str,
    current_farmer: Optional[Farmer] = None,
    include_schedule: bool = True,
) -> Dict[str, Any]:
    """Runs live ML prediction for an authenticated farmer's registered field.
    Enforces strict farmer data isolation by verifying field ownership.
    """
    field = db.query(Field).filter(Field.field_id == field_id).first()
    if not field:
        raise ValueError(f"Field '{field_id}' not found.")

    if current_farmer is not None and field.farmer_id != current_farmer.farmer_id:
        raise PermissionError(f"Access denied: Field '{field_id}' does not belong to the authenticated farmer.")

    # Engineer full feature set
    features = engineer_features_for_field(db, field)

    result = predict_from_features(features)
    result["field_id"] = field.field_id
    result["farmer_id"] = field.farmer_id
    result["field_name"] = field.field_name
    result["crop_type"] = field.crop_type
    result["crop_growth_stage"] = field.growth_stage
    result["soil_type"] = field.soil_type
    result["field_area_acres"] = float(field.area_acres)

    # Attach optimized time-slotted schedule
    if include_schedule:
        schedule_output = optimize_irrigation_schedule([
            {
                "field": field,
                "requires_irrigation": (result["prediction"] == 1),
                "recommended_volume_liters": result["recommended_volume_liters"],
                "soil_moisture_pct": features["soil_moisture_pct"],
                "rain_prob_pct": features["weather_rainfall_prob_pct"],
                "crop_growth_stage": field.growth_stage,
            }
        ])
        result["optimized_schedule"] = schedule_output["plans"][0] if schedule_output["plans"] else None

    return result
