"""
Dataset loader and feature definitions for KrishiJal ML Irrigation Prediction.
"""
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging
import pandas as pd
from sklearn.model_selection import train_test_split

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
DEFAULT_CSV_PATH = DATA_DIR / "krishijal_ml_irrigation_dataset.csv"

# Preprocessing Feature Specifications
NUMERICAL_FEATURES: List[str] = [
    "soil_moisture_pct",
    "soil_temperature_c",
    "air_temperature_c",
    "weather_temperature_c",
    "weather_humidity_pct",
    "weather_rainfall_prob_pct",
    "weather_wind_speed_kmh",
    "soil_ph",
    "field_area_acres",
    "days_since_sowing",
    "moisture_lag_1",
    "moisture_change_rate",
]

CATEGORICAL_FEATURES: List[str] = [
    "crop_type",
    "soil_type",
    "crop_growth_stage",
]

FEATURE_COLUMNS: List[str] = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
TARGET_COLUMN: str = "requires_irrigation"
FALLBACK_TARGET_COLUMN: str = "irrigation_required_heuristic"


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

    # Target resolution: support both 'requires_irrigation' and 'irrigation_required_heuristic'
    target_col = TARGET_COLUMN if TARGET_COLUMN in df.columns else FALLBACK_TARGET_COLUMN
    if target_col not in df.columns:
        raise KeyError(f"Target column not found in dataset. Expected '{TARGET_COLUMN}' or '{FALLBACK_TARGET_COLUMN}'.")

    # Drop duplicate records based on sensor_id and timestamp if available
    initial_rows = len(df)
    if "sensor_id" in df.columns and "reading_timestamp_utc" in df.columns:
        df = df.drop_duplicates(subset=["sensor_id", "reading_timestamp_utc"], keep="last")

    # Fill missing values for numerical and categorical features
    for col in NUMERICAL_FEATURES:
        if col in df.columns:
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val if pd.notna(median_val) else 0.0)
        else:
            df[col] = 0.0

    for col in CATEGORICAL_FEATURES:
        if col in df.columns:
            df[col] = df[col].fillna("Unknown").astype(str).str.strip()
        else:
            df[col] = "Unknown"

    # Ensure target is binary int (0 or 1)
    df[target_col] = df[target_col].fillna(0).astype(int)

    X = df[FEATURE_COLUMNS].copy()
    y = df[target_col].copy()

    metadata = {
        "dataset_path": str(path),
        "total_records": len(df),
        "deduplicated_count": initial_rows - len(df),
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

    # Stratified split ensuring both classes exist in y
    class_counts = y.value_counts()
    stratify = y if len(class_counts) > 1 and class_counts.min() >= 2 else None

    return train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify,
    )
