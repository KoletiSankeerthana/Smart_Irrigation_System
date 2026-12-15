"""
Dataset loader and feature definitions for KrishiJal ML Irrigation Prediction.
Ensures consistent training and inference feature schemas, deduplication,
missing-value handling, outlier validation, and leakage prevention.
"""
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import hashlib
import logging
import pandas as pd
from sklearn.model_selection import train_test_split

logger = logging.getLogger(__name__)

_ENV_DATA_DIR = os.getenv("ML_DATA_DIR", "").strip()
DATA_DIR = Path(_ENV_DATA_DIR) if _ENV_DATA_DIR else (Path(__file__).resolve().parent.parent.parent / "data")
DEFAULT_CSV_PATH = DATA_DIR / "krishijal_ml_irrigation_dataset.csv"

# Complete Feature Specifications across all 4 Agronomic Categories
NUMERICAL_FEATURES: List[str] = [
    # Soil Moisture Telemetry
    "soil_moisture_pct",
    "soil_temperature_c",
    "soil_ph",
    "moisture_lag_1",
    "moisture_lag_2",
    "moisture_change_rate",
    "soil_moisture_min_window",
    "soil_moisture_max_window",
    "soil_moisture_avg_window",
    # Weather Forecast Features
    "air_temperature_c",
    "weather_temperature_c",
    "weather_humidity_pct",
    "weather_rainfall_prob_pct",
    "expected_precipitation_mm",
    "weather_wind_speed_kmh",
    "vapor_pressure_deficit_kpa",
    "reference_evapotranspiration_et0_mm",
    "weather_water_demand_mm",
    # Crop Growth Stage Features
    "field_area_acres",
    "days_since_sowing",
    "crop_coefficient_kc",
    "crop_evapotranspiration_etc_mm",
    # Historical Water Usage Features
    "hours_since_last_irrigation",
    "previous_irrigation_volume_liters",
    "water_usage_3d_rolling_liters",
    "water_usage_7d_rolling_liters",
    "average_water_consumption_liters",
    "total_water_usage_liters",
    "irrigation_events_count",
]

CATEGORICAL_FEATURES: List[str] = [
    "crop_type",
    "soil_type",
    "crop_growth_stage",
]

FEATURE_COLUMNS: List[str] = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
TARGET_COLUMN: str = "requires_irrigation"
FALLBACK_TARGET_COLUMN: str = "irrigation_required_heuristic"
VOLUME_TARGET_COLUMN: str = "recommended_water_liters"


def load_dataset(
    csv_path: Optional[Path] = None,
) -> Tuple[pd.DataFrame, pd.Series, Dict[str, Any]]:
    """
    Loads, validates, and cleans the ML training dataset from CSV.
    Separates the feature matrix X and target vector y.
    """
    path = csv_path or DEFAULT_CSV_PATH
    if not path.exists():
        raise FileNotFoundError(f"ML dataset not found at {path}. Build the dataset first.")

    df = pd.read_csv(path)
    if df.empty:
        raise ValueError("ML dataset is empty.")

    # Target resolution
    target_col = TARGET_COLUMN if TARGET_COLUMN in df.columns else FALLBACK_TARGET_COLUMN
    if target_col not in df.columns:
        raise KeyError(f"Target column not found in dataset. Expected '{TARGET_COLUMN}' or '{FALLBACK_TARGET_COLUMN}'.")

    # Sort chronologically if timestamp is present to support leak-free temporal splits
    if "reading_timestamp_utc" in df.columns:
        df = df.sort_values("reading_timestamp_utc", kind="mergesort").reset_index(drop=True)

    # Drop duplicate records
    initial_rows = len(df)
    if "sensor_id" in df.columns and "reading_timestamp_utc" in df.columns:
        df = df.drop_duplicates(subset=["sensor_id", "reading_timestamp_utc"], keep="last").reset_index(drop=True)

    # Outlier bounds clamping for physical telemetry integrity
    bounds = {
        "soil_moisture_pct": (0.0, 100.0),
        "weather_humidity_pct": (0.0, 100.0),
        "weather_rainfall_prob_pct": (0.0, 100.0),
        "soil_ph": (0.0, 14.0),
        "soil_temperature_c": (-10.0, 70.0),
        "air_temperature_c": (-20.0, 60.0),
        "weather_temperature_c": (-20.0, 60.0),
    }
    for col, (low, high) in bounds.items():
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").clip(lower=low, upper=high)

    # Fill missing values cleanly
    missing_before_imputation = 0
    for col in NUMERICAL_FEATURES:
        if col in df.columns:
            series = pd.to_numeric(df[col], errors="coerce")
            missing_before_imputation += int(series.isna().sum())
            median_val = series.median()
            df[col] = series.fillna(median_val if pd.notna(median_val) else 0.0)
        else:
            df[col] = 0.0

    for col in CATEGORICAL_FEATURES:
        if col in df.columns:
            missing_before_imputation += int(df[col].isna().sum())
            df[col] = df[col].fillna("Unknown").astype(str).str.strip()
        else:
            df[col] = "Unknown"

    df[target_col] = pd.to_numeric(df[target_col], errors="coerce").fillna(0).astype(int)

    X = df[FEATURE_COLUMNS].copy()
    y = df[target_col].copy()

    # Compute dataset fingerprint for MLflow reproducibility
    csv_bytes = path.read_bytes()
    dataset_fingerprint = hashlib.sha256(csv_bytes).hexdigest()[:16]

    metadata = {
        "dataset_path": str(path),
        "dataset_fingerprint": dataset_fingerprint,
        "total_records": len(df),
        "deduplicated_count": initial_rows - len(df),
        "missing_before_imputation": missing_before_imputation,
        "feature_count": len(FEATURE_COLUMNS),
        "numerical_features": NUMERICAL_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "target_column": target_col,
        "target_distribution": {
            "0_NoIrrigation": int((y == 0).sum()),
            "1_RequiresIrrigation": int((y == 1).sum()),
            "positive_ratio": round(float((y == 1).mean()), 4),
        },
    }

    return X, y, metadata


def get_train_test_splits(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.20,
    random_state: int = 42,
    chronological: bool = False,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """
    Creates train-test splits for ML training and evaluation.
    If chronological=True, splits sequentially based on index/temporal order to prevent lookahead leakage.
    Otherwise, uses stratified random splitting for balanced representation across target classes.
    """
    if chronological:
        split_idx = int(len(X) * (1.0 - test_size))
        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
        return X_train, X_test, y_train, y_test

    class_counts = y.value_counts()
    stratify = y if len(class_counts) > 1 and class_counts.min() >= 2 else None

    return train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify,
    )
