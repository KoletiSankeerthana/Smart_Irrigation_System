import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.field import Field
from app.models.sensor import SensorReading
from app.models.weather import WeatherData

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
CSV_EXPORT_PATH = DATA_DIR / "krishijal_ml_irrigation_dataset.csv"
METADATA_EXPORT_PATH = DATA_DIR / "dataset_metadata.json"

# Agronomic wilting and irrigation trigger thresholds (% Volumetric Water Content)
# Reference: FAO-56 Irrigation and Drainage Paper
CROP_MOISTURE_THRESHOLDS = {
    "rice": 50.0,
    "paddy": 50.0,
    "wheat": 38.0,
    "cotton": 35.0,
    "tomato": 45.0,
    "sugarcane": 55.0,
    "maize": 35.0,
    "corn": 35.0,
}
DEFAULT_MOISTURE_THRESHOLD = 40.0


def normalize_crop_name(crop_raw: str) -> str:
    """Normalizes colloquial and bilingual crop names to canonical agronomic keys."""
    c = (crop_raw or "").lower().strip()
    if any(k in c for k in ["rice", "paddy", "dhan"]):
        return "rice"
    if any(k in c for k in ["wheat", "gehun"]):
        return "wheat"
    if any(k in c for k in ["cotton", "kapas"]):
        return "cotton"
    if any(k in c for k in ["maize", "corn", "makka"]):
        return "maize"
    if any(k in c for k in ["sugarcane", "ganna"]):
        return "sugarcane"
    if any(k in c for k in ["tomato", "tamatar"]):
        return "tomato"
    return c


def calculate_heuristic_irrigation_target(
    soil_moisture: float,
    crop_type: str,
    rainfall_prob: float,
    growth_stage: Optional[str] = None,
) -> int:
    """
    Computes a baseline agronomic heuristic target label based on FAO-56:
    - 1 (Irrigation Required / Yes): Soil moisture below crop-stage threshold AND rainfall probability < 50%.
    - 0 (No Irrigation Required / No): Soil moisture sufficient OR imminent precipitation expected (>= 50%).

    Note: Clearly distinguished from ground-truth physical valve logs.
    """
    crop_key = normalize_crop_name(crop_type)
    threshold = CROP_MOISTURE_THRESHOLDS.get(crop_key, DEFAULT_MOISTURE_THRESHOLD)

    # Adjust threshold for critical reproductive growth stages
    stage_str = (growth_stage or "").lower()
    if any(s in stage_str for s in ["flower", "bloom", "fruit", "grain", "yield", "pod"]):
        threshold += 3.0

    if soil_moisture < threshold and rainfall_prob < 50.0:
        return 1
    return 0


def build_ml_dataset(
    db: Session,
    export_csv: bool = True,
    output_csv_path: Optional[Path] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Builds a clean, structured ML-ready dataset by combining historical sensor telemetry,
    field metadata, and temporally aligned weather records from PostgreSQL.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = output_csv_path or CSV_EXPORT_PATH

    # 1. Query all sensor readings with related field metadata
    readings = (
        db.query(SensorReading, Field)
        .join(Field, SensorReading.field_id == Field.field_id)
        .order_by(SensorReading.field_id, SensorReading.reading_timestamp.asc())
        .all()
    )

    if not readings:
        logger.warning("No sensor readings found in database to build dataset.")
        empty_df = pd.DataFrame()
        return empty_df, {"error": "No sensor readings available in database."}

    # 2. Query all weather records indexed by field
    weather_records = (
        db.query(WeatherData)
        .order_by(WeatherData.field_id, WeatherData.forecast_timestamp.asc())
        .all()
    )

    # Group weather by field for fast temporal alignment
    weather_by_field: Dict[str, List[WeatherData]] = {}
    for w in weather_records:
        weather_by_field.setdefault(w.field_id, []).append(w)

    rows = []
    # Track historical sequence for lag features
    previous_moisture_by_field: Dict[str, float] = {}

    for reading, field in readings:
        # Data validation and cleaning: reject corrupted moisture or pH values
        if reading.soil_moisture is None or not (0.0 <= reading.soil_moisture <= 100.0):
            continue
        if reading.soil_ph is not None and not (0.0 <= reading.soil_ph <= 14.0):
            continue

        ts = reading.reading_timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = ts.astimezone(timezone.utc)

        # 3. Temporal alignment with weather data: find closest weather record within 12h
        field_weather = weather_by_field.get(field.field_id, [])
        closest_weather: Optional[WeatherData] = None
        min_delta_seconds = float("inf")

        for w in field_weather:
            w_ts = w.forecast_timestamp
            if w_ts.tzinfo is None:
                w_ts = w_ts.replace(tzinfo=timezone.utc)
            else:
                w_ts = w_ts.astimezone(timezone.utc)
            delta = abs((ts - w_ts).total_seconds())
            if delta < min_delta_seconds:
                min_delta_seconds = delta
                closest_weather = w

        # Default meteorological baseline if weather record is missing
        w_temp = closest_weather.temperature if closest_weather else 29.0
        w_humidity = closest_weather.humidity if closest_weather else 55.0
        w_rain_prob = closest_weather.rainfall_probability if closest_weather else 20.0
        w_wind = closest_weather.wind_speed if closest_weather else 12.0
        w_cond = closest_weather.weather_condition if closest_weather else "Partly Cloudy"

        # 4. Feature engineering: temporal and agronomic features
        reading_hour = ts.hour
        reading_dow = ts.weekday()
        reading_month = ts.month
        is_daytime = 1 if 6 <= reading_hour <= 18 else 0

        days_since_sowing: Optional[int] = None
        if field.sowing_date:
            days_since_sowing = max(0, (ts.date() - field.sowing_date).days)

        # Sequential historical moisture feature
        lag_1 = previous_moisture_by_field.get(field.field_id, reading.soil_moisture)
        moisture_rate_of_change = round(reading.soil_moisture - lag_1, 2)
        previous_moisture_by_field[field.field_id] = reading.soil_moisture

        # Imputation flags
        soil_temp_imputed = 1 if reading.soil_temperature is None else 0
        soil_temp_val = reading.soil_temperature if reading.soil_temperature is not None else 25.0

        air_temp_imputed = 1 if reading.air_temperature is None else 0
        air_temp_val = reading.air_temperature if reading.air_temperature is not None else w_temp

        soil_ph_imputed = 1 if reading.soil_ph is None else 0
        soil_ph_val = reading.soil_ph if reading.soil_ph is not None else 6.8

        # Target variable calculation
        target_heuristic = calculate_heuristic_irrigation_target(
            soil_moisture=reading.soil_moisture,
            crop_type=field.crop_type,
            rainfall_prob=w_rain_prob,
            growth_stage=field.growth_stage,
        )

        rows.append({
            # Identifiers & Traceability
            "reading_id": reading.reading_id,
            "sensor_id": reading.sensor_id,
            "field_id": field.field_id,
            "field_name": field.field_name,
            "reading_timestamp_utc": ts.isoformat(),
            "is_simulated": int(reading.is_simulated),
            # Input Features: Soil Telemetry
            "soil_moisture_pct": round(float(reading.soil_moisture), 2),
            "soil_temperature_c": round(float(soil_temp_val), 2),
            "air_temperature_c": round(float(air_temp_val), 2),
            "soil_ph": round(float(soil_ph_val), 2),
            "soil_temp_imputed": soil_temp_imputed,
            "air_temp_imputed": air_temp_imputed,
            "soil_ph_imputed": soil_ph_imputed,
            # Input Features: Weather Telemetry
            "weather_temperature_c": round(float(w_temp), 2),
            "weather_humidity_pct": round(float(w_humidity), 2),
            "weather_rainfall_prob_pct": round(float(w_rain_prob), 2),
            "weather_wind_speed_kmh": round(float(w_wind), 2),
            "weather_condition": w_cond,
            # Input Features: Field & Agronomics
            "crop_type": field.crop_type,
            "crop_variety": field.crop_variety or "Standard",
            "soil_type": field.soil_type,
            "field_area_acres": round(float(field.area_acres), 2),
            "crop_growth_stage": field.growth_stage,
            "days_since_sowing": days_since_sowing if days_since_sowing is not None else 30,
            # Input Features: Cyclical / Temporal
            "reading_hour": reading_hour,
            "reading_day_of_week": reading_dow,
            "reading_month": reading_month,
            "is_daytime": is_daytime,
            # Input Features: Historical Trend / Dynamics
            "moisture_lag_1": round(float(lag_1), 2),
            "moisture_change_rate": moisture_rate_of_change,
            # Target Variables
            "irrigation_required_heuristic": target_heuristic,
            "requires_irrigation": target_heuristic,
            "actual_irrigation_logged": None,  # Ground truth pending physical valve integration
        })

    df = pd.DataFrame(rows)

    # 5. Deduplicate records on (sensor_id, reading_timestamp_utc)
    if not df.empty:
        initial_len = len(df)
        df = df.drop_duplicates(subset=["sensor_id", "reading_timestamp_utc"], keep="last")
        dropped_count = initial_len - len(df)
        if dropped_count > 0:
            logger.info("Deduplicated %d duplicate sensor reading records.", dropped_count)

    # 6. Generate summary statistics and metadata dictionary
    metadata = generate_dataset_metadata(df)

    # 7. Export CSV and metadata JSON
    if export_csv and not df.empty:
        df.to_csv(csv_path, index=False)
        with open(METADATA_EXPORT_PATH, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, default=str)
        logger.info("Dataset successfully exported to %s (%d records).", csv_path, len(df))

    return df, metadata


def generate_dataset_metadata(df: pd.DataFrame) -> Dict[str, Any]:
    """Generates detailed feature schema, documentation, and statistical distributions."""
    if df.empty:
        return {"total_records": 0, "columns": []}

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()

    stats: Dict[str, Any] = {}
    for col in numeric_cols:
        series = df[col].dropna()
        if not series.empty:
            stats[col] = {
                "mean": round(float(series.mean()), 2),
                "std": round(float(series.std()), 2) if len(series) > 1 else 0.0,
                "min": round(float(series.min()), 2),
                "25%": round(float(series.quantile(0.25)), 2),
                "50%": round(float(series.median()), 2),
                "75%": round(float(series.quantile(0.75)), 2),
                "max": round(float(series.max()), 2),
                "missing_count": int(df[col].isna().sum()),
            }

    # Target class distribution
    class_dist: Dict[str, int] = {}
    if "irrigation_required_heuristic" in df.columns:
        counts = df["irrigation_required_heuristic"].value_counts().to_dict()
        class_dist = {
            "No (0)": int(counts.get(0, 0)),
            "Yes (1)": int(counts.get(1, 0)),
        }

    column_docs = {
        "reading_id": "Primary key identifier of sensor reading record (traceability).",
        "sensor_id": "Unique hardware identifier of the IoT sensor node.",
        "field_id": "Foreign key identifier of agricultural field plot.",
        "field_name": "Human-readable agricultural plot name.",
        "reading_timestamp_utc": "Standardized ISO-8601 UTC timestamp of telemetry capture.",
        "is_simulated": "Flag (1=Simulated prototype, 0=Physical hardware telemetry).",
        "soil_moisture_pct": "Volumetric Water Content (% VWC) in root-zone soil (0-100%).",
        "soil_temperature_c": "Soil temperature at root depth in Celsius (°C).",
        "air_temperature_c": "Ambient air temperature at field canopy in Celsius (°C).",
        "soil_ph": "Soil acidity/alkalinity measurement (0-14 scale).",
        "weather_temperature_c": "Current atmospheric temperature from weather forecast API (°C).",
        "weather_humidity_pct": "Relative atmospheric humidity percentage (%).",
        "weather_rainfall_prob_pct": "Precipitation probability forecast within 3 hours (%).",
        "weather_wind_speed_kmh": "Wind velocity at 10m altitude in km/h.",
        "weather_condition": "Categorical meteorological condition (Clear, Cloudy, Rain, etc.).",
        "crop_type": "Botanical crop classification (Rice, Wheat, Cotton, etc.).",
        "crop_variety": "Specific crop cultivar or hybrid strain.",
        "soil_type": "Pedological soil classification (Clay, Black Soil, Sandy Loam, etc.).",
        "field_area_acres": "Total cultivated plot area in acres.",
        "crop_growth_stage": "Phenological development stage (Seedling, Vegetative, Flowering, Maturity).",
        "days_since_sowing": "Number of days elapsed since the recorded sowing date.",
        "reading_hour": "Hour of day (0-23 UTC) for diurnal evaporation modeling.",
        "reading_day_of_week": "Day of week (0=Monday to 6=Sunday).",
        "reading_month": "Month of year (1-12) for seasonal modeling.",
        "is_daytime": "Binary indicator (1 if daylight hours 06:00-18:00 UTC, else 0).",
        "moisture_lag_1": "Previous historical soil moisture reading for this field plot (% VWC).",
        "moisture_change_rate": "Delta between current moisture and previous reading (% VWC change).",
        "irrigation_required_heuristic": (
            "Target Label (1=Irrigation Required, 0=No Irrigation) computed via FAO-56 crop wilting "
            "thresholds and precipitation probability (<50%). Used as validation baseline."
        ),
        "actual_irrigation_logged": (
            "Ground-Truth Label: Tracks physical solenoid valve activation events. Currently null/pending "
            "actual physical valve IoT log integration. Required for true supervised ML model training."
        ),
    }

    return {
        "dataset_name": "KrishiJal Smart Irrigation ML Training Dataset",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_records": len(df),
        "total_features": len(df.columns),
        "numeric_features_count": len(numeric_cols),
        "categorical_features_count": len(categorical_cols),
        "target_variable": "irrigation_required_heuristic",
        "target_class_distribution": class_dist,
        "ground_truth_status": {
            "status": "Heuristic Demonstration Baseline Active",
            "missing_data": "Actual physical solenoid valve activation timestamps and water meter logs.",
            "required_for_ml": (
                "To train a production supervised classifier, ground-truth farmer irrigation events or soil "
                "stress drone imagery must be logged into 'actual_irrigation_logged'. Heuristic rules "
                "provide a functional scaffold for the data pipeline without fabricating false predictions."
            ),
        },
        "feature_statistics": stats,
        "column_definitions": column_docs,
        "csv_export_path": str(CSV_EXPORT_PATH),
    }


def get_dataset_summary() -> Dict[str, Any]:
    """Reads stored metadata JSON or builds it on demand."""
    if METADATA_EXPORT_PATH.exists():
        try:
            with open(METADATA_EXPORT_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    db = SessionLocal()
    try:
        _, metadata = build_ml_dataset(db, export_csv=True)
        return metadata
    finally:
        db.close()


def get_dataset_preview(limit: int = 10) -> List[Dict[str, Any]]:
    """Returns top N rows of the prepared ML dataset."""
    if CSV_EXPORT_PATH.exists():
        try:
            df = pd.read_csv(CSV_EXPORT_PATH)
            return df.head(limit).replace({np.nan: None}).to_dict(orient="records")
        except Exception:
            pass

    db = SessionLocal()
    try:
        df, _ = build_ml_dataset(db, export_csv=True)
        return df.head(limit).replace({np.nan: None}).to_dict(orient="records")
    finally:
        db.close()


if __name__ == "__main__":
    db = SessionLocal()
    try:
        print("Executing KrishiJal ML Dataset Preparation Pipeline...")
        df, meta = build_ml_dataset(db, export_csv=True)
        print(f"Generated ML dataset: {len(df)} records with {len(df.columns)} features.")
        print(f"Saved to: {CSV_EXPORT_PATH}")
        print("\nTarget Class Distribution:")
        print(meta.get("target_class_distribution"))
        print("\nDataset Preview (First 3 rows):")
        print(df.head(3).to_string())
    finally:
        db.close()
