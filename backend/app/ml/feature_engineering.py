"""Feature Engineering Module for KrishiJal Smart Irrigation.

Combines:
1. Soil Moisture Telemetry (current, lags, rate-of-change, deficit %)
2. Weather Forecasts (temperature, humidity, wind, rainfall prob, VPD, ET0)
3. Crop Growth Stage & Dynamics (crop type, variety, stage, Kc, ETc, days since sowing)
4. Historical Water Usage Patterns (3-day and 7-day rolling liters, event frequency, dry-down velocity)
"""
import math
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.field import Field
from app.models.sensor import SensorReading
from app.models.weather import WeatherData
from app.services.threshold_utils import resolve_field_thresholds
from app.models.irrigation import IrrigationHistory


# Structured feature inventory grouped by agronomic domain for frontend/API inspection
FEATURE_GROUPS: Dict[str, List[str]] = {
    "soil_moisture": [
        "soil_moisture_pct",
        "soil_temperature_c",
        "soil_ph",
        "moisture_lag_1",
        "moisture_lag_2",
        "moisture_change_rate",
        "soil_moisture_min_window",
        "soil_moisture_max_window",
        "soil_moisture_avg_window",
        "moisture_trend",
        "soil_drying_velocity_pct_per_day",
    ],
    "weather_forecast": [
        "weather_temperature_c",
        "air_temperature_c",
        "weather_humidity_pct",
        "weather_rainfall_prob_pct",
        "expected_precipitation_mm",
        "weather_wind_speed_kmh",
        "vapor_pressure_deficit_kpa",
        "reference_evapotranspiration_et0_mm",
        "weather_water_demand_mm",
        "weather_condition",
    ],
    "crop_growth_stage": [
        "crop_type",
        "crop_variety",
        "crop_growth_stage",
        "planting_date",
        "days_since_sowing",
        "crop_coefficient_kc",
        "crop_evapotranspiration_etc_mm",
        "field_area_acres",
        "soil_type",
    ],
    "historical_water_usage": [
        "hours_since_last_irrigation",
        "previous_irrigation_volume_liters",
        "water_usage_3d_rolling_liters",
        "water_usage_7d_rolling_liters",
        "average_water_consumption_liters",
        "total_water_usage_liters",
        "irrigation_events_count",
        "water_deficit_mm",
        "water_deficit_liters",
    ],
}


# FAO-56 Reference Crop Coefficients (Kc) across growth stages
CROP_STAGE_KC: Dict[str, Dict[str, float]] = {
    "rice": {
        "seedling": 1.05,
        "vegetative": 1.10,
        "flowering": 1.25,
        "yield formation": 1.20,
        "maturity": 0.95,
        "default": 1.15,
    },
    "wheat": {
        "seedling": 0.40,
        "vegetative": 0.85,
        "flowering": 1.15,
        "yield formation": 1.10,
        "maturity": 0.45,
        "default": 0.85,
    },
    "cotton": {
        "seedling": 0.45,
        "vegetative": 0.75,
        "flowering": 1.15,
        "yield formation": 1.05,
        "maturity": 0.65,
        "default": 0.85,
    },
    "maize": {
        "seedling": 0.40,
        "vegetative": 0.80,
        "flowering": 1.20,
        "yield formation": 1.15,
        "maturity": 0.60,
        "default": 0.85,
    },
    "sugarcane": {
        "seedling": 0.40,
        "vegetative": 0.80,
        "flowering": 1.25,
        "yield formation": 0.75,
        "maturity": 0.50,
        "default": 1.05,
    },
    "tomato": {
        "seedling": 0.50,
        "vegetative": 0.75,
        "flowering": 1.15,
        "yield formation": 1.10,
        "maturity": 0.80,
        "default": 0.85,
    },
}

# Soil Field Capacity (FC) & Wilting Point (WP) estimates (% VWC)
SOIL_HYDROLOGY: Dict[str, Dict[str, float]] = {
    "clay": {"fc": 42.0, "wp": 22.0, "bulk_density": 1.25},
    "black soil": {"fc": 40.0, "wp": 20.0, "bulk_density": 1.30},
    "loamy": {"fc": 32.0, "wp": 14.0, "bulk_density": 1.40},
    "red soil": {"fc": 28.0, "wp": 12.0, "bulk_density": 1.45},
    "sandy loam": {"fc": 22.0, "wp": 9.0, "bulk_density": 1.50},
    "sandy": {"fc": 16.0, "wp": 6.0, "bulk_density": 1.55},
}


def calculate_vapor_pressure_deficit(temp_c: float, relative_humidity_pct: float) -> float:
    """Calculates Vapor Pressure Deficit (VPD in kPa).
    VPD = es - ea, where es is saturation vapor pressure and ea is actual vapor pressure.
    """
    # Tetens formula for saturation vapor pressure (kPa)
    es = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    ea = es * (max(0.0, min(100.0, relative_humidity_pct)) / 100.0)
    return round(max(0.0, es - ea), 3)


def calculate_reference_et0(temp_c: float, humidity_pct: float, wind_speed_kmh: float) -> float:
    """Simplified Hargreaves-Samani / Penman-Monteith daily Reference Evapotranspiration (ET0 in mm/day)."""
    # Base daily radiation proxy based on mean temp and diurnal range
    t_mean = max(10.0, temp_c)
    vpd = calculate_vapor_pressure_deficit(temp_c, humidity_pct)
    wind_m_s = wind_speed_kmh / 3.6
    # Evaporative demand driven by thermal energy, VPD, and wind advection
    et0 = 0.0023 * (t_mean + 17.8) * math.sqrt(max(1.0, 12.0)) * 0.408 * 8.5
    advective_factor = 1.0 + (0.15 * wind_m_s) + (0.35 * vpd)
    return round(max(1.0, min(12.0, et0 * (advective_factor / 2.0))), 2)


def get_crop_kc(crop_name: str, growth_stage: Optional[str]) -> float:
    """Returns the crop coefficient Kc for the specified crop and phenological stage."""
    c = (crop_name or "").lower().strip()
    stage = (growth_stage or "").lower().strip()

    matched_crop = None
    for k in CROP_STAGE_KC.keys():
        if k in c or ("paddy" in c and k == "rice") or ("corn" in c and k == "maize"):
            matched_crop = k
            break

    if matched_crop is None:
        # Generic agronomic crop coefficient fallback when specialty crop is not in CROP_STAGE_KC
        if any(s in stage for s in ("flower", "bloom", "yield", "grain", "fruit")):
            return 1.10
        if "seedling" in stage:
            return 0.50
        if "matur" in stage:
            return 0.65
        return 0.85

    profile = CROP_STAGE_KC[matched_crop]
    for sk, kc in profile.items():
        if sk in stage:
            return kc
    return profile.get("default", 0.85)


def is_known_crop(crop_name: Optional[str]) -> bool:
    c = (crop_name or "").lower().strip()
    if not c:
        return False
    return any(k in c for k in CROP_STAGE_KC.keys()) or ("paddy" in c) or ("corn" in c)


def calculate_water_deficit_volume(
    field_area_acres: float,
    current_moisture_pct: float,
    soil_type: str,
    crop_name: str,
    effective_root_depth_cm: float = 30.0,
) -> Tuple[float, float]:
    """Calculates:
    1. Soil water depletion in mm depth (deficit_mm).
    2. Gross water volume in Liters required to replenish root-zone to Field Capacity.
       1 mm of water over 1 acre = 4,046.86 Liters.
    """
    s_key = (soil_type or "").lower().strip()
    soil_props = SOIL_HYDROLOGY.get("loamy")
    for k, v in SOIL_HYDROLOGY.items():
        if k in s_key:
            soil_props = v
            break

    target_fc = soil_props["fc"]
    # Depletion fraction
    moisture_deficit_pct = max(0.0, target_fc - current_moisture_pct)
    # Volumetric water depth (mm) = (% deficit / 100) * root depth (mm)
    root_depth_mm = effective_root_depth_cm * 10.0
    deficit_mm = round((moisture_deficit_pct / 100.0) * root_depth_mm, 2)

    # Convert mm to Liters for the field area:
    # 1 mm over 1 acre = 4,046.86 Liters
    liters_per_mm_acre = 4046.86
    # Efficiency factor for precision drip application (~90% application efficiency)
    efficiency = 0.90
    required_liters = round((deficit_mm * field_area_acres * liters_per_mm_acre) / efficiency, 0)
    return deficit_mm, max(0.0, required_liters)


def engineer_features_for_field(
    db: Session,
    field: Field,
    latest_reading: Optional[SensorReading] = None,
    latest_weather: Optional[WeatherData] = None,
    reference_ts: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Extracts, transforms, and engineers a full agronomic feature vector for a registered field.
    Strictly filters historical telemetry & irrigation records <= reference_ts to prevent data leakage.
    """
    now = reference_ts or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    # 1. Resolve Telemetry (no lookahead beyond reference_ts)
    if not latest_reading:
        latest_reading = (
            db.query(SensorReading)
            .filter(SensorReading.field_id == field.field_id, SensorReading.reading_timestamp <= now)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )

    # 2. Historical sensor sequence (for lags, rate of change, window min/max/mean)
    past_readings = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field.field_id, SensorReading.reading_timestamp <= now)
        .order_by(SensorReading.reading_timestamp.desc())
        .limit(6)
        .all()
    )

    has_sensor_reading = latest_reading is not None
    reading_ts = None
    reading_age_hours: Optional[float] = None
    reading_is_stale = False
    reading_valid = False
    if latest_reading is not None:
        r_ts = latest_reading.reading_timestamp
        if r_ts is not None:
            reading_ts = r_ts if r_ts.tzinfo else r_ts.replace(tzinfo=timezone.utc)
            reading_age_hours = round(max(0.0, (now - reading_ts).total_seconds() / 3600.0), 2)
            reading_is_stale = reading_age_hours > 6.0
        sm_raw = latest_reading.soil_moisture
        if sm_raw is not None and 0.0 <= float(sm_raw) <= 100.0:
            reading_valid = True

    current_sm = float(latest_reading.soil_moisture) if (latest_reading and latest_reading.soil_moisture is not None) else None
    model_sm = current_sm if current_sm is not None else 35.0
    lag_1 = float(past_readings[1].soil_moisture) if len(past_readings) > 1 and past_readings[1].soil_moisture is not None else model_sm
    lag_2 = float(past_readings[2].soil_moisture) if len(past_readings) > 2 and past_readings[2].soil_moisture is not None else lag_1

    # Moisture change rate (%/hr) and window statistics
    delta_sm = model_sm - lag_1
    change_rate = round(delta_sm, 2)
    sm_history = [float(r.soil_moisture) for r in past_readings if r.soil_moisture is not None] or [model_sm]
    min_sm = min(sm_history)
    max_sm = max(sm_history)
    avg_sm = round(float(np.mean(sm_history)), 2)
    moisture_trend = "dropping" if change_rate < -0.5 else "rising" if change_rate > 0.5 else "stable"

    # 3. Weather Features (prioritize freshest live record for this field)
    if not latest_weather:
        latest_weather = (
            db.query(WeatherData)
            .filter(WeatherData.field_id == field.field_id)
            .order_by(WeatherData.is_live.desc(), WeatherData.created_at.desc(), WeatherData.forecast_timestamp.desc())
            .first()
        )

    if latest_weather:
        temp_c = float(latest_weather.temperature)
        humidity_pct = float(latest_weather.humidity)
        rain_prob = float(latest_weather.rainfall_probability)
        wind_kmh = float(latest_weather.wind_speed)
        weather_cond = latest_weather.weather_condition
        weather_is_live = bool(latest_weather.is_live)
        weather_provider = latest_weather.provider
        et0_mm = (
            float(latest_weather.et0_mm)
            if getattr(latest_weather, "et0_mm", None) is not None
            else calculate_reference_et0(temp_c, humidity_pct, wind_kmh)
        )
        expected_precipitation_mm = (
            float(latest_weather.expected_precipitation_mm)
            if getattr(latest_weather, "expected_precipitation_mm", None) is not None
            else round((rain_prob / 100.0) * (15.0 if "rain" in weather_cond.lower() or "storm" in weather_cond.lower() else 3.5), 2)
        )
    else:
        # Neutral baseline only when no DB weather record exists at all (flagged as unavailable)
        temp_c = float(latest_reading.air_temperature) if (latest_reading and latest_reading.air_temperature is not None) else 25.0
        humidity_pct = 50.0
        rain_prob = 0.0
        wind_kmh = 10.0
        weather_cond = "Unknown"
        weather_is_live = False
        weather_provider = "unavailable"
        et0_mm = calculate_reference_et0(temp_c, humidity_pct, wind_kmh)
        expected_precipitation_mm = 0.0

    # Engineered Atmospheric Indices
    vpd_kpa = calculate_vapor_pressure_deficit(temp_c, humidity_pct)

    # 4. Crop Dynamics & Kc
    crop_kc = get_crop_kc(field.crop_type, field.growth_stage)
    etc_mm = round(crop_kc * et0_mm, 2)
    weather_water_demand_mm = max(0.0, round(etc_mm - expected_precipitation_mm, 2))

    days_sowing = 30
    if field.sowing_date:
        delta_days = (now.date() - field.sowing_date).days
        days_sowing = max(1, delta_days)

    # 5. Historical Water Usage Patterns & Irrigation History
    area_raw = float(field.area_acres) if field.area_acres is not None else 0.0
    area = area_raw if area_raw > 0 else 3.0
    has_crop_info = bool(field.crop_type and field.crop_type.strip() and area_raw > 0)
    crop_known = is_known_crop(field.crop_type)

    insufficient_reasons: List[str] = []
    if not has_sensor_reading:
        insufficient_reasons.append("no_sensor_reading")
    elif not reading_valid:
        insufficient_reasons.append("invalid_sensor_reading")
    if not (field.crop_type and field.crop_type.strip()):
        insufficient_reasons.append("missing_crop_type")
    if area_raw <= 0:
        insufficient_reasons.append("invalid_field_area")
    insufficient_data = len(insufficient_reasons) > 0

    deficit_mm, water_deficit_liters = calculate_water_deficit_volume(
        field_area_acres=area,
        current_moisture_pct=model_sm,
        soil_type=field.soil_type,
        crop_name=field.crop_type,
    )

    # Baseline theoretical daily consumption
    daily_consumption_liters = etc_mm * area * 4046.86 * 0.85
    baseline_3d_liters = round(daily_consumption_liters * 2.8, 0)
    baseline_7d_liters = round(daily_consumption_liters * 6.5, 0)

    # Query actual logged irrigation events strictly BEFORE reference_ts (prevent target leakage)
    history_before_now = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.field_id == field.field_id,
            IrrigationHistory.started_at < now,
        )
        .order_by(IrrigationHistory.started_at.desc())
        .all()
    )
    last_irr = history_before_now[0] if history_before_now else None
    if last_irr and last_irr.started_at:
        last_start = last_irr.started_at
        if last_start.tzinfo is None:
            last_start = last_start.replace(tzinfo=timezone.utc)
        hours_since_last_irrigation = round(max(0.0, (now - last_start).total_seconds() / 3600.0), 1)
        previous_irrigation_volume_l = float(last_irr.water_volume_liters or 0.0)
    else:
        hours_since_last_irrigation = 48.0
        previous_irrigation_volume_l = round(deficit_mm * area * 4046.86 * 0.85, 0)

    three_days_ago = now - timedelta(days=3)
    seven_days_ago = now - timedelta(days=7)
    recent_3d_records = []
    recent_7d_records = []
    metered_volumes: List[float] = []
    metered_7d_volumes: List[float] = []
    for h in history_before_now:
        if h.water_volume_liters is not None and float(h.water_volume_liters) > 0:
            metered_volumes.append(float(h.water_volume_liters))
        if h.started_at:
            h_ts = h.started_at if h.started_at.tzinfo else h.started_at.replace(tzinfo=timezone.utc)
            if h_ts >= three_days_ago:
                recent_3d_records.append(h)
            if h_ts >= seven_days_ago:
                recent_7d_records.append(h)
                if h.water_volume_liters is not None and float(h.water_volume_liters) > 0:
                    metered_7d_volumes.append(float(h.water_volume_liters))

    total_events_count = len(history_before_now)
    actual_recorded_water_7d_liters: Optional[float] = (
        round(sum(metered_7d_volumes), 1) if metered_7d_volumes else None
    )
    total_water_usage_liters = round(sum(metered_volumes), 0) if metered_volumes else baseline_7d_liters
    average_water_consumption_liters = (
        round(sum(metered_volumes) / len(metered_volumes), 1)
        if metered_volumes
        else round(daily_consumption_liters, 1)
    )

    usage_3d_liters = (
        round(sum(float(h.water_volume_liters) for h in recent_3d_records if h.water_volume_liters is not None), 0)
        if any(h.water_volume_liters is not None for h in recent_3d_records) else baseline_3d_liters
    )
    usage_7d_liters = (
        round(sum(metered_7d_volumes), 0)
        if metered_7d_volumes else baseline_7d_liters
    )

    # Soil drying velocity (% drop per 24 hours)
    drying_velocity = round(abs(min(0.0, model_sm - lag_2)) * 1.5, 2)

    return {
        "field_id": field.field_id,
        "field_name": field.field_name,
        "crop_type": field.crop_type,
        "crop_variety": field.crop_variety or "Standard",
        "crop_growth_stage": field.growth_stage or "Vegetative",
        "soil_type": field.soil_type or "Loamy",
        "field_area_acres": area_raw if area_raw > 0 else area,
        "planting_date": field.sowing_date.isoformat() if field.sowing_date else None,
        "days_since_sowing": days_sowing,
        "min_threshold_pct": resolve_field_thresholds(
            field.crop_type,
            getattr(field, "moisture_threshold_min", None),
            getattr(field, "moisture_threshold_max", None),
        )[0],
        "max_threshold_pct": resolve_field_thresholds(
            field.crop_type,
            getattr(field, "moisture_threshold_min", None),
            getattr(field, "moisture_threshold_max", None),
        )[1],
        # Telemetry & Soil Moisture Indices (Category A)
        "soil_moisture_pct": model_sm,
        "actual_soil_moisture_pct": current_sm,
        "has_sensor_reading": has_sensor_reading,
        "reading_valid": reading_valid,
        "reading_timestamp": reading_ts.isoformat() if reading_ts else None,
        "reading_age_hours": reading_age_hours,
        "reading_is_stale": reading_is_stale,
        "reading_is_simulated": bool(latest_reading.is_simulated) if latest_reading is not None else None,
        "has_weather_data": latest_weather is not None,
        "weather_timestamp": (
            (latest_weather.created_at or latest_weather.forecast_timestamp).isoformat()
            if latest_weather and (latest_weather.created_at or latest_weather.forecast_timestamp)
            else None
        ),
        "has_crop_info": has_crop_info,
        "crop_known": crop_known,
        "has_irrigation_history": total_events_count > 0,
        "actual_recorded_water_7d_liters": actual_recorded_water_7d_liters,
        "irrigation_frequency_7d": len(recent_7d_records),
        "insufficient_data": insufficient_data,
        "insufficient_reasons": insufficient_reasons,
        "soil_temperature_c": float(latest_reading.soil_temperature) if (latest_reading and latest_reading.soil_temperature is not None) else 25.0,
        "soil_ph": float(latest_reading.soil_ph) if (latest_reading and latest_reading.soil_ph is not None) else 6.8,
        "moisture_lag_1": lag_1,
        "moisture_lag_2": lag_2,
        "moisture_change_rate": change_rate,
        "soil_moisture_min_window": min_sm,
        "soil_moisture_max_window": max_sm,
        "soil_moisture_avg_window": avg_sm,
        "moisture_trend": moisture_trend,
        # Weather & Atmospheric Forecast (Category B)
        "weather_temperature_c": temp_c,
        "air_temperature_c": temp_c,
        "weather_humidity_pct": humidity_pct,
        "weather_rainfall_prob_pct": rain_prob,
        "weather_wind_speed_kmh": wind_kmh,
        "weather_condition": weather_cond,
        "weather_is_live": weather_is_live,
        "weather_provider": weather_provider,
        "vapor_pressure_deficit_kpa": vpd_kpa,
        "reference_evapotranspiration_et0_mm": et0_mm,
        "expected_precipitation_mm": expected_precipitation_mm,
        "weather_water_demand_mm": weather_water_demand_mm,
        # Crop Phenology & Evapotranspiration (Category C)
        "crop_coefficient_kc": crop_kc,
        "crop_evapotranspiration_etc_mm": etc_mm,
        # Historical Water Usage Patterns (Category D)
        "hours_since_last_irrigation": hours_since_last_irrigation,
        "previous_irrigation_volume_liters": previous_irrigation_volume_l,
        "water_usage_3d_rolling_liters": usage_3d_liters,
        "water_usage_7d_rolling_liters": usage_7d_liters,
        "average_water_consumption_liters": average_water_consumption_liters,
        "total_water_usage_liters": total_water_usage_liters,
        "irrigation_events_count": total_events_count,
        "soil_drying_velocity_pct_per_day": drying_velocity,
        "water_deficit_mm": deficit_mm,
        "water_deficit_liters": water_deficit_liters,
        "feature_groups": FEATURE_GROUPS,
        "engineered_at": now.isoformat(),
    }


def compute_engineered_features_from_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Derives full agronomic feature set (VPD, ET0, Kc, ETc, water deficit, rolling baselines)
    from a direct simulation request payload so direct prediction uses the exact same feature schema.
    """
    sm = float(payload.get("soil_moisture_pct", 35.0))
    lag_1 = float(payload.get("moisture_lag_1") if payload.get("moisture_lag_1") is not None else sm)
    lag_2 = float(payload.get("moisture_lag_2") if payload.get("moisture_lag_2") is not None else lag_1)
    change_rate = float(payload.get("moisture_change_rate") if payload.get("moisture_change_rate") is not None else round(sm - lag_1, 2))
    temp_c = float(payload.get("weather_temperature_c") or payload.get("air_temperature_c") or 28.0)
    humidity_pct = float(payload.get("weather_humidity_pct") if payload.get("weather_humidity_pct") is not None else 55.0)
    rain_prob = float(payload.get("weather_rainfall_prob_pct") if payload.get("weather_rainfall_prob_pct") is not None else 15.0)
    wind_kmh = float(payload.get("weather_wind_speed_kmh") if payload.get("weather_wind_speed_kmh") is not None else 12.0)
    area = float(payload.get("field_area_acres") or 3.0)
    crop = str(payload.get("crop_type") or "Wheat")
    soil = str(payload.get("soil_type") or "Loamy")
    stage = str(payload.get("crop_growth_stage") or "Vegetative")

    vpd_kpa = calculate_vapor_pressure_deficit(temp_c, humidity_pct)
    et0_mm = calculate_reference_et0(temp_c, humidity_pct, wind_kmh)
    expected_precip_mm = float(
        payload.get("expected_precipitation_mm")
        if payload.get("expected_precipitation_mm") is not None
        else round((rain_prob / 100.0) * (12.0 if rain_prob >= 50 else 3.0), 2)
    )
    kc = get_crop_kc(crop, stage)
    etc_mm = round(kc * et0_mm, 2)
    weather_demand_mm = max(0.0, round(etc_mm - expected_precip_mm, 2))
    deficit_mm, deficit_liters = calculate_water_deficit_volume(area, sm, soil, crop)
    daily_liters = round(etc_mm * area * 4046.86 * 0.85, 1)

    return {
        "soil_moisture_pct": sm,
        "soil_temperature_c": float(payload.get("soil_temperature_c") or 25.0),
        "air_temperature_c": float(payload.get("air_temperature_c") or temp_c),
        "weather_temperature_c": temp_c,
        "weather_humidity_pct": humidity_pct,
        "weather_rainfall_prob_pct": rain_prob,
        "expected_precipitation_mm": expected_precip_mm,
        "weather_wind_speed_kmh": wind_kmh,
        "vapor_pressure_deficit_kpa": vpd_kpa,
        "reference_evapotranspiration_et0_mm": et0_mm,
        "weather_water_demand_mm": weather_demand_mm,
        "soil_ph": float(payload.get("soil_ph") or 6.8),
        "field_area_acres": area,
        "days_since_sowing": int(payload.get("days_since_sowing") or 30),
        "crop_coefficient_kc": kc,
        "crop_evapotranspiration_etc_mm": etc_mm,
        "moisture_lag_1": lag_1,
        "moisture_lag_2": lag_2,
        "moisture_change_rate": change_rate,
        "soil_moisture_min_window": min(sm, lag_1, lag_2),
        "soil_moisture_max_window": max(sm, lag_1, lag_2),
        "soil_moisture_avg_window": round((sm + lag_1 + lag_2) / 3.0, 2),
        "hours_since_last_irrigation": float(payload.get("hours_since_last_irrigation") or 48.0),
        "previous_irrigation_volume_liters": float(payload.get("previous_irrigation_volume_liters") or round(deficit_liters * 0.8, 0)),
        "water_usage_3d_rolling_liters": float(payload.get("water_usage_3d_rolling_liters") or round(daily_liters * 2.8, 0)),
        "water_usage_7d_rolling_liters": float(payload.get("water_usage_7d_rolling_liters") or round(daily_liters * 6.5, 0)),
        "average_water_consumption_liters": daily_liters,
        "total_water_usage_liters": round(daily_liters * 6.5, 0),
        "irrigation_events_count": int(payload.get("irrigation_events_count") or 0),
        "water_deficit_mm": deficit_mm,
        "water_deficit_liters": deficit_liters,
        "crop_type": crop,
        "soil_type": soil,
        "crop_growth_stage": stage,
    }
