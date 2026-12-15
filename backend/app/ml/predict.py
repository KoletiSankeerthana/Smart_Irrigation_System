"""Inference service for KrishiJal ML Irrigation Prediction.

Supports:
1. Preloading trained pipelines & preprocessor at backend startup with artifact validation.
2. Direct multi-feature inference (Need, Confidence, Predicted Volume in Liters).
3. Authenticated field telemetry lookups with strict farmer data isolation.
4. Feature engineering integration (ET0, ETc, VPD, historical usage).
5. Time-slotted schedule generation per field.
"""
from datetime import datetime, timezone
import json
import logging
import math
from typing import Any, Dict, Optional

import joblib
import pandas as pd
from sqlalchemy.orm import Session

from app.ml.dataset_loader import (
    FEATURE_COLUMNS,
    NUMERICAL_FEATURES,
    CATEGORICAL_FEATURES,
)
from app.ml.lstm_model import LSTM_MODEL_PATH
from app.ml.train_model import (
    MODEL_SAVE_PATH,
    VOLUME_MODEL_SAVE_PATH,
    PREPROCESSOR_SAVE_PATH,
    METADATA_SAVE_PATH,
    train_and_select_best_model,
)
from app.ml.feature_engineering import (
    engineer_features_for_field,
    compute_engineered_features_from_payload,
    calculate_water_deficit_volume,
)
from app.ml.schedule_optimizer import optimize_irrigation_schedule
from app.models.farmer import Farmer
from app.models.field import Field

logger = logging.getLogger(__name__)

_PIPELINE = None
_VOLUME_PIPELINE = None
_PREPROCESSOR = None
_MODEL_LOAD_ERRORS: Dict[str, str] = {}


def reload_models() -> Dict[str, Any]:
    """Clears cached model references and reloads artifacts from disk."""
    global _PIPELINE, _VOLUME_PIPELINE, _PREPROCESSOR
    _PIPELINE = None
    _VOLUME_PIPELINE = None
    _PREPROCESSOR = None
    return preload_models()


def preload_models() -> Dict[str, Any]:
    """Loads saved classifier, volume regressor, and preprocessor pipelines into memory
    with explicit artifact validation and corruption checks.
    """
    global _PIPELINE, _VOLUME_PIPELINE, _PREPROCESSOR, _MODEL_LOAD_ERRORS
    _MODEL_LOAD_ERRORS = {}

    if not MODEL_SAVE_PATH.exists():
        logger.info("Classifier artifact not found on disk; running initial training...")
        try:
            train_and_select_best_model()
        except Exception as e:
            _MODEL_LOAD_ERRORS["classifier"] = f"Initial training failed: {e}"

    if MODEL_SAVE_PATH.exists():
        try:
            loaded = joblib.load(MODEL_SAVE_PATH)
            # Validate expected pipeline interface & schema alignment
            if not hasattr(loaded, "predict"):
                raise TypeError("Classifier artifact missing predict() method.")
            _PIPELINE = loaded
        except Exception as e:
            _PIPELINE = None
            _MODEL_LOAD_ERRORS["classifier"] = f"Corrupted or incompatible classifier artifact: {e}"
            logger.error(_MODEL_LOAD_ERRORS["classifier"])
    else:
        _MODEL_LOAD_ERRORS["classifier"] = "Classifier model file not found."

    if VOLUME_MODEL_SAVE_PATH.exists():
        try:
            loaded_vol = joblib.load(VOLUME_MODEL_SAVE_PATH)
            if not hasattr(loaded_vol, "predict"):
                raise TypeError("Volume regressor artifact missing predict() method.")
            _VOLUME_PIPELINE = loaded_vol
        except Exception as e:
            _VOLUME_PIPELINE = None
            _MODEL_LOAD_ERRORS["volume_regressor"] = f"Corrupted volume artifact: {e}"
            logger.warning(_MODEL_LOAD_ERRORS["volume_regressor"])

    if PREPROCESSOR_SAVE_PATH.exists():
        try:
            _PREPROCESSOR = joblib.load(PREPROCESSOR_SAVE_PATH)
        except Exception as e:
            _PREPROCESSOR = None
            _MODEL_LOAD_ERRORS["preprocessor"] = f"Corrupted preprocessor artifact: {e}"

    return get_artifact_status()


def get_artifact_status() -> Dict[str, Any]:
    return {
        "classifier_loaded": _PIPELINE is not None,
        "volume_regressor_loaded": _VOLUME_PIPELINE is not None,
        "preprocessor_loaded": _PREPROCESSOR is not None,
        "classifier_exists_on_disk": MODEL_SAVE_PATH.exists(),
        "volume_regressor_exists_on_disk": VOLUME_MODEL_SAVE_PATH.exists(),
        "preprocessor_exists_on_disk": PREPROCESSOR_SAVE_PATH.exists(),
        "lstm_weights_exists": LSTM_MODEL_PATH.exists(),
        "lstm_serving_note": (
            "PyTorch LSTM weights are logged in MLflow; live inference uses calibrated RandomForest/GradientBoostingRegressor."
        ),
        "errors": _MODEL_LOAD_ERRORS,
    }


def get_model_pipeline():
    """Returns the cached Scikit-learn Classifier Pipeline."""
    global _PIPELINE
    if _PIPELINE is not None:
        return _PIPELINE
    preload_models()
    if _PIPELINE is None:
        raise RuntimeError(_MODEL_LOAD_ERRORS.get("classifier", "Trained classification model is unavailable."))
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
        except Exception as e:
            logger.warning("Volume pipeline load error: %s", e)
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
    air_temp = float(features.get("weather_temperature_c", features.get("air_temperature_c", 25.0)))
    et0_mm = float(features.get("reference_evapotranspiration_et0_mm", 4.0))
    etc_mm = float(features.get("crop_evapotranspiration_etc_mm", et0_mm))
    expected_precip_mm = float(features.get("expected_precipitation_mm", 0.0))

    reasons = []
    if prediction == 1:
        reasons.append(f"Soil moisture at {moisture:.1f}% indicates significant root-zone moisture depletion for {crop}.")
        if rain_prob < 30.0 and expected_precip_mm < 3.0:
            reasons.append(f"Expected rainfall is insufficient ({rain_prob:.0f}% probability, {expected_precip_mm:.1f} mm), requiring planned irrigation.")
        elif rain_prob < 55.0 and expected_precip_mm < 5.0:
            reasons.append(f"Forecast rainfall ({rain_prob:.0f}%, ~{expected_precip_mm:.1f} mm) is insufficient to replenish soil reserves.")
        if air_temp >= 33.0 or et0_mm >= 5.5:
            reasons.append(f"Elevated temperature ({air_temp:.1f}°C), ET₀ ({et0_mm:.2f} mm/day), and crop ETc ({etc_mm:.2f} mm/day) increase water demand.")
        if any(s in stage.lower() for s in ["flower", "bloom", "fruit", "grain", "yield", "pod"]):
            reasons.append(f"Crop is currently in the critical {stage} phase, where water stress directly impacts final yield.")
        action = f"Apply ~{volume_liters:,.0f} Liters of precision irrigation to restore soil moisture to optimal field capacity."
    else:
        if rain_prob >= 55.0 or expected_precip_mm >= 5.0:
            reasons.append(f"Significant rainfall expected ({rain_prob:.0f}% probability, ~{expected_precip_mm:.1f} mm); irrigation postponed to prevent waterlogging.")
        else:
            reasons.append(f"Current soil moisture ({moisture:.1f}%) is well within healthy field capacity for {crop} (ETc {etc_mm:.2f} mm/day).")
        if air_temp > 34.0:
            reasons.append(f"High ambient temperature ({air_temp:.1f}°C, ET₀ {et0_mm:.2f} mm/day) observed; continued sensor monitoring recommended.")
        action = "Maintain current irrigation schedule; no supplemental watering required today."

    return {
        "summary": "Irrigation Required" if prediction == 1 else "No Irrigation Needed",
        "action": action,
        "key_factors": reasons,
    }


def predict_from_features(feature_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Runs ML model inference on an input feature dictionary, with safe rule-based fallback if ML artifacts or outputs are invalid."""
    meta = get_model_metadata()
    prod_reg = meta.get("production_registry") or {}

    # Fill any omitted engineered features for direct simulation consistency
    if "reference_evapotranspiration_et0_mm" not in feature_dict or "crop_coefficient_kc" not in feature_dict:
        merged = compute_engineered_features_from_payload(feature_dict)
        merged.update({k: v for k, v in feature_dict.items() if v is not None})
        feature_dict = merged

    row: Dict[str, Any] = {}
    for col in NUMERICAL_FEATURES:
        val = feature_dict.get(col, 0.0)
        try:
            num = float(val) if val is not None else 0.0
            row[col] = 0.0 if (math.isnan(num) or math.isinf(num)) else num
        except (ValueError, TypeError):
            row[col] = 0.0

    for col in CATEGORICAL_FEATURES:
        val = feature_dict.get(col, "Unknown")
        row[col] = str(val).strip() if val else "Unknown"

    df_input = pd.DataFrame([row])[FEATURE_COLUMNS]

    ml_available = True
    fallback_reason: Optional[str] = None
    prob_0: Optional[float] = None
    prob_1: Optional[float] = None
    confidence: Optional[float] = None
    pred: Optional[int] = None

    try:
        pipeline = get_model_pipeline()
        raw_pred = int(pipeline.predict(df_input)[0])
        if raw_pred not in (0, 1):
            raise ValueError(f"Invalid classifier output: {raw_pred}")
        pred = raw_pred

        if hasattr(pipeline, "predict_proba"):
            proba = pipeline.predict_proba(df_input)[0]
            p0 = float(proba[0])
            p1 = float(proba[1])
            if any(math.isnan(x) or math.isinf(x) or x < 0.0 or x > 1.0 for x in (p0, p1)):
                raise ValueError("Invalid classifier probability output.")
            prob_0 = round(p0, 4)
            prob_1 = round(p1, 4)
            confidence = round((prob_1 if pred == 1 else prob_0) * 100.0, 1)
    except Exception as ml_exc:
        ml_available = False
        fallback_reason = f"ML classifier unavailable or returned invalid output ({type(ml_exc).__name__}); using agronomic threshold fallback."
        sm = float(row.get("soil_moisture_pct", 45.0))
        thr_min = float(feature_dict.get("min_threshold_pct") or 42.0)
        rain_p = float(row.get("weather_rainfall_prob_pct", 0.0))
        precip = float(row.get("expected_precipitation_mm", 0.0))
        pred = 1 if (sm < thr_min and rain_p < 55.0 and precip < 5.0) else 0

    vol_pipeline = get_volume_pipeline() if ml_available else None
    ml_predicted_vol: Optional[float] = None
    if pred == 1:
        if vol_pipeline is not None:
            try:
                raw_vol = float(vol_pipeline.predict(df_input)[0])
                if math.isnan(raw_vol) or math.isinf(raw_vol) or raw_vol < 0.0:
                    raise ValueError("Invalid regressor volume output")
                ml_predicted_vol = max(200.0, raw_vol)
            except Exception as v_exc:
                if not fallback_reason:
                    fallback_reason = f"ML volume regressor fallback ({type(v_exc).__name__}); computed from soil water deficit."
        if ml_predicted_vol is not None:
            predicted_vol = ml_predicted_vol
        else:
            _, predicted_vol = calculate_water_deficit_volume(
                field_area_acres=float(feature_dict.get("field_area_acres", 3.0)),
                current_moisture_pct=float(feature_dict.get("soil_moisture_pct", 30.0)),
                soil_type=str(feature_dict.get("soil_type", "Loamy")),
                crop_name=str(feature_dict.get("crop_type", "Crop")),
            )

        temp_c = float(row.get("weather_temperature_c", 27.0))
        et0_mm = float(row.get("reference_evapotranspiration_et0_mm", 4.2))
        expected_precip_mm = float(row.get("expected_precipitation_mm", 0.0))
        area_acres = float(row.get("field_area_acres", 3.0))
        if temp_c >= 33.0 or et0_mm >= 5.5:
            predicted_vol *= min(1.20, 1.0 + max(0.0, (et0_mm - 4.5) * 0.05))
        if expected_precip_mm >= 1.5:
            effective_rain_liters = expected_precip_mm * 0.7 * area_acres * 4046.86
            predicted_vol = max(200.0, predicted_vol - effective_rain_liters)
    else:
        predicted_vol = 0.0

    enriched_features = {**row}
    for extra_key in ("weather_condition", "moisture_trend", "water_deficit_liters"):
        if extra_key in feature_dict:
            enriched_features[extra_key] = feature_dict[extra_key]

    explanation = explain_prediction(
        enriched_features,
        pred,
        confidence if confidence is not None else 0.0,
        predicted_vol,
    )
    if fallback_reason:
        explanation["key_factors"].append(fallback_reason)

    probabilities: Dict[str, Optional[float]] = {
        "no_irrigation": prob_0,
        "requires_irrigation": prob_1,
    }

    return {
        "prediction": pred,
        "label": "Irrigation Required" if pred == 1 else "No Irrigation Needed",
        "confidence_pct": confidence,
        "ml_available": ml_available,
        "fallback_reason": fallback_reason,
        "recommended_volume_liters": round(predicted_vol, 0),
        "ml_predicted_volume_liters": round(ml_predicted_vol, 0) if ml_predicted_vol is not None else None,
        "probabilities": probabilities,
        "explanation": explanation,
        "input_features": row,
        "model_used": meta.get("best_model", "RandomForest") if ml_available else "AgronomicRuleEngine",
        "volume_model_used": meta.get("best_volume_model", "GradientBoostingRegressor") if vol_pipeline is not None else "WaterDeficitFormula",
        "model_version": str(prod_reg.get("version", "1")) if ml_available else None,
        "mlflow_run_id": prod_reg.get("source_run_id") if ml_available else None,
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
    }


def predict_for_field(
    db: Session,
    field_id: str,
    current_farmer: Optional[Farmer] = None,
    include_schedule: bool = True,
) -> Dict[str, Any]:
    """Runs live ML + agronomic prediction for an authenticated farmer's registered field."""
    field = db.query(Field).filter(Field.field_id == field_id).first()
    if not field:
        raise ValueError(f"Field '{field_id}' not found.")

    if current_farmer is not None and field.farmer_id != current_farmer.farmer_id:
        raise PermissionError(f"Access denied: Field '{field_id}' does not belong to the authenticated farmer.")

    features = engineer_features_for_field(db, field)
    insufficient_data = bool(features.get("insufficient_data", False))
    reading_is_stale = bool(features.get("reading_is_stale", False))
    if not features.get("has_sensor_reading", True) or not features.get("reading_valid", True):
        input_freshness = "unavailable"
    elif reading_is_stale:
        input_freshness = "stale"
    else:
        input_freshness = "fresh"

    if insufficient_data:
        reasons = ", ".join(features.get("insufficient_reasons") or ["insufficient_data"])
        result: Dict[str, Any] = {
            "prediction": 0,
            "label": "Insufficient Data",
            "confidence_pct": None,
            "ml_available": False,
            "fallback_reason": f"Insufficient verified field data ({reasons}); ML prediction withheld.",
            "recommended_volume_liters": 0.0,
            "ml_predicted_volume_liters": None,
            "probabilities": {"no_irrigation": None, "requires_irrigation": None},
            "explanation": {
                "summary": "Insufficient Data",
                "action": "Collect valid soil moisture telemetry and verify crop/field parameters before irrigating.",
                "key_factors": [f"Missing or invalid required inputs: {reasons}."],
            },
            "input_features": features,
            "model_used": "AgronomicDataGuard",
            "volume_model_used": None,
            "model_version": None,
            "mlflow_run_id": None,
            "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        }
    else:
        result = predict_from_features(features)
        if reading_is_stale:
            stale_hrs = features.get("reading_age_hours")
            stale_note = f"Sensor reading is stale ({stale_hrs}h old > 6h threshold); verify moisture before irrigating."
            result["fallback_reason"] = (
                f"{result['fallback_reason']} {stale_note}".strip()
                if result.get("fallback_reason")
                else stale_note
            )

    result["field_id"] = field.field_id
    result["input_features"] = {**features, **result.get("input_features", {})}
    result["farmer_id"] = field.farmer_id
    result["field_name"] = field.field_name
    result["location"] = f"{field.district}, {field.state}" if field.district else field.location
    result["crop_type"] = field.crop_type
    result["crop_growth_stage"] = field.growth_stage or "Vegetative"
    result["growth_stage"] = field.growth_stage or "Vegetative"
    result["soil_type"] = field.soil_type
    result["field_area_acres"] = float(field.area_acres or 0.0)
    result["current_soil_moisture"] = features.get("actual_soil_moisture_pct")
    result["input_freshness"] = input_freshness
    result["reading_is_stale"] = reading_is_stale
    result["reading_age_hours"] = features.get("reading_age_hours")
    result["reading_timestamp"] = features.get("reading_timestamp")
    result["reading_is_simulated"] = features.get("reading_is_simulated")
    result["insufficient_data"] = insufficient_data
    result["insufficient_reasons"] = features.get("insufficient_reasons", [])
    result["actual_recorded_water_7d_liters"] = features.get("actual_recorded_water_7d_liters")
    result["has_weather_data"] = features.get("has_weather_data", False)
    result["irrigation_required"] = bool(result["prediction"] == 1 and not insufficient_data)
    result["predicted_water_quantity_liters"] = (
        None if insufficient_data else result["recommended_volume_liters"]
    )
    result["weather_consideration"] = (
        f"Temp: {features['weather_temperature_c']:.1f}°C, "
        f"Humidity: {features['weather_humidity_pct']:.0f}%, "
        f"Rain: {features['weather_rainfall_prob_pct']:.0f}% ({features['expected_precipitation_mm']:.1f} mm), "
        f"ET₀: {features['reference_evapotranspiration_et0_mm']:.2f} mm/day, "
        f"ETc: {features['crop_evapotranspiration_etc_mm']:.2f} mm/day, "
        f"Condition: {features.get('weather_condition', 'Clear')}, "
        f"VPD: {features.get('vapor_pressure_deficit_kpa', 1.2):.2f} kPa"
        if features.get("has_weather_data", False)
        else "Weather data unavailable — rainfall forecast check skipped; evaluated from soil & crop parameters."
    )
    result["weather_snapshot"] = {
        "temperature_c": features["weather_temperature_c"] if features.get("has_weather_data") else None,
        "humidity_pct": features["weather_humidity_pct"] if features.get("has_weather_data") else None,
        "rainfall_probability_pct": features["weather_rainfall_prob_pct"] if features.get("has_weather_data") else None,
        "expected_precipitation_mm": features["expected_precipitation_mm"] if features.get("has_weather_data") else None,
        "wind_speed_kmh": features["weather_wind_speed_kmh"] if features.get("has_weather_data") else None,
        "et0_mm": features["reference_evapotranspiration_et0_mm"],
        "etc_mm": features["crop_evapotranspiration_etc_mm"],
        "vpd_kpa": features["vapor_pressure_deficit_kpa"],
        "weather_condition": features.get("weather_condition", "Unknown"),
        "is_live": features.get("weather_is_live", False),
        "provider": features.get("weather_provider", "unavailable"),
    }

    if include_schedule:
        min_thr = features.get("min_threshold_pct")
        max_thr = features.get("max_threshold_pct")
        schedule_output = optimize_irrigation_schedule([
            {
                "field": field,
                "requires_irrigation": result["irrigation_required"],
                "recommended_volume_liters": (None if insufficient_data else result["recommended_volume_liters"]),
                "ml_predicted_volume_liters": result.get("ml_predicted_volume_liters"),
                "actual_recorded_water_7d_liters": features.get("actual_recorded_water_7d_liters"),
                "irrigation_frequency_7d": features.get("irrigation_frequency_7d", 0),
                "soil_moisture_pct": features.get("actual_soil_moisture_pct"),
                "min_threshold_pct": min_thr,
                "max_threshold_pct": max_thr,
                "rain_prob_pct": features["weather_rainfall_prob_pct"] if features.get("has_weather_data") else None,
                "expected_precipitation_mm": features["expected_precipitation_mm"] if features.get("has_weather_data") else None,
                "temperature_c": features["weather_temperature_c"] if features.get("has_weather_data") else None,
                "et0_mm": features["reference_evapotranspiration_et0_mm"],
                "etc_mm": features["crop_evapotranspiration_etc_mm"],
                "weather_consideration": result["weather_consideration"],
                "has_weather_data": features.get("has_weather_data", False),
                "insufficient_data": insufficient_data,
                "insufficient_reasons": features.get("insufficient_reasons", []),
                "reading_is_stale": reading_is_stale,
                "reading_age_hours": features.get("reading_age_hours"),
                "reading_timestamp": features.get("reading_timestamp"),
                "reading_is_simulated": features.get("reading_is_simulated"),
                "input_freshness": input_freshness,
                "crop_growth_stage": field.growth_stage,
                "model_used": result["model_used"],
                "model_version": result["model_version"],
                "ml_available": result.get("ml_available", False),
                "confidence_pct": result.get("confidence_pct"),
                "fallback_reason": result.get("fallback_reason"),
                "prediction_timestamp": result.get("prediction_timestamp"),
            }
        ])
        plan = schedule_output["plans"][0] if schedule_output["plans"] else None
        result["optimized_schedule"] = plan
        if plan:
            result["recommended_start_time"] = plan.get("recommended_start_time", "06:00 AM")
            result["estimated_duration_minutes"] = plan.get("duration_minutes", 0)
        else:
            result["recommended_start_time"] = "06:00 AM"
            result["estimated_duration_minutes"] = 45
    else:
        result["recommended_start_time"] = "06:00 AM"
        result["estimated_duration_minutes"] = 45

    return result
