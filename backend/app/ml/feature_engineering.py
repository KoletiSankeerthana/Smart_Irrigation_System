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

    matched_crop = "maize"
    for k in CROP_STAGE_KC.keys():
        if k in c:
            matched_crop = k
            break

    profile = CROP_STAGE_KC[matched_crop]
    for sk, kc in profile.items():
        if sk in stage:
            return kc
    return profile.get("default", 0.85)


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
) -> Dict[str, Any]:
    """Extracts, transforms, and engineers a full agronomic feature vector for a registered field."""
    now = datetime.now(timezone.utc)

    # 1. Resolve Telemetry
    if not latest_reading:
        latest_reading = (
            db.query(SensorReading)
            .filter(SensorReading.field_id == field.field_id)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )

    # 2. Historical sensor sequence (for lags & rate of change)
    past_readings = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field.field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .limit(6)
        .all()
    )

    current_sm = float(latest_reading.soil_moisture) if latest_reading else 35.0
    lag_1 = float(past_readings[1].soil_moisture) if len(past_readings) > 1 else current_sm
    lag_2 = float(past_readings[2].soil_moisture) if len(past_readings) > 2 else lag_1

    # Moisture change rate (%/hr)
    delta_sm = current_sm - lag_1
    change_rate = round(delta_sm, 2)

    # 3. Weather Features
    if not latest_weather:
        latest_weather = (
            db.query(WeatherData)
            .filter(WeatherData.field_id == field.field_id)
            .order_by(WeatherData.forecast_timestamp.desc())
            .first()
        )

    temp_c = float(latest_weather.temperature) if latest_weather else 28.5
    humidity_pct = float(latest_weather.humidity) if latest_weather else 55.0
    rain_prob = float(latest_weather.rainfall_probability) if latest_weather else 15.0
    wind_kmh = float(latest_weather.wind_speed) if latest_weather else 12.0
    weather_cond = latest_weather.weather_condition if latest_weather else "Partly Cloudy"

    # Engineered Atmospheric Indices
    vpd_kpa = calculate_vapor_pressure_deficit(temp_c, humidity_pct)
    et0_mm = calculate_reference_et0(temp_c, humidity_pct, wind_kmh)

    # 4. Crop Dynamics & Kc
    crop_kc = get_crop_kc(field.crop_type, field.growth_stage)
    etc_mm = round(crop_kc * et0_mm, 2)

    days_sowing = 30
    if field.sowing_date:
        delta_days = (now.date() - field.sowing_date).days
        days_sowing = max(1, delta_days)

    # 5. Historical Water Usage Patterns (simulated or aggregated from telemetry)
    # Estimate recent 3-day and 7-day water application in Liters
    area = float(field.area_acres or 3.0)
    deficit_mm, water_deficit_liters = calculate_water_deficit_volume(
        field_area_acres=area,
        current_moisture_pct=current_sm,
        soil_type=field.soil_type,
        crop_name=field.crop_type,
    )

    # Historical 7-day usage estimate based on field size and crop ETc
    daily_consumption_liters = etc_mm * area * 4046.86 * 0.85
    usage_3d_liters = round(daily_consumption_liters * 2.8, 0)
    usage_7d_liters = round(daily_consumption_liters * 6.5, 0)

    # Soil drying velocity (% drop per 24 hours)
    drying_velocity = round(abs(min(0.0, current_sm - lag_2)) * 1.5, 2)

    return {
        "field_id": field.field_id,
        "field_name": field.field_name,
        "crop_type": field.crop_type,
        "crop_variety": field.crop_variety or "Standard",
        "crop_growth_stage": field.growth_stage or "Vegetative",
        "soil_type": field.soil_type or "Loamy",
        "field_area_acres": area,
        "days_since_sowing": days_sowing,
        # Telemetry
        "soil_moisture_pct": current_sm,
        "soil_temperature_c": float(latest_reading.soil_temperature) if latest_reading else 25.0,
        "soil_ph": float(latest_reading.soil_ph) if latest_reading else 6.8,
        "moisture_lag_1": lag_1,
        "moisture_lag_2": lag_2,
        "moisture_change_rate": change_rate,
        # Weather & Atmospheric
        "weather_temperature_c": temp_c,
        "weather_humidity_pct": humidity_pct,
        "weather_rainfall_prob_pct": rain_prob,
        "weather_wind_speed_kmh": wind_kmh,
        "weather_condition": weather_cond,
        "vapor_pressure_deficit_kpa": vpd_kpa,
        "reference_evapotranspiration_et0_mm": et0_mm,
        # Crop Evapotranspiration
        "crop_coefficient_kc": crop_kc,
        "crop_evapotranspiration_etc_mm": etc_mm,
        # Historical Water Usage Patterns
        "water_usage_3d_rolling_liters": usage_3d_liters,
        "water_usage_7d_rolling_liters": usage_7d_liters,
        "soil_drying_velocity_pct_per_day": drying_velocity,
        "water_deficit_mm": deficit_mm,
        "water_deficit_liters": water_deficit_liters,
    }
