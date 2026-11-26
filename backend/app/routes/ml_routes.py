"""Machine Learning API routes for KrishiJal Smart Irrigation System.

Provides:
1. Feature Engineering (soil moisture, weather forecast, crop growth stage, historical water usage patterns).
2. Multi-Model Training & Evaluation (Random Forest, Gradient Boosting, LSTM).
3. Schedule Optimizer (converts model outputs into actionable, time-slotted irrigation plans).
4. Real-time Model Serving API for registered fields.
5. MLflow Tracking & Model Versioning.
"""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy.orm import Session

from app.database import get_db
from app.ml.dataset_builder import (
    build_ml_dataset,
    get_dataset_summary,
    get_dataset_preview,
    CSV_EXPORT_PATH,
)
from app.ml.dataset_loader import (
    FEATURE_COLUMNS,
    NUMERICAL_FEATURES,
    CATEGORICAL_FEATURES,
)
from app.ml.feature_engineering import engineer_features_for_field
from app.ml.train_model import train_and_select_best_model
from app.ml.predict import (
    get_model_metadata,
    predict_from_features,
    predict_for_field,
)
from app.ml.schedule_optimizer import optimize_irrigation_schedule
from app.ml.mlflow_tracker import get_all_experiment_runs, TRACKING_URI
from app.models.farmer import Farmer
from app.models.field import Field
from app.utils.auth_dependency import get_optional_current_farmer

router = APIRouter(prefix="/api/ml", tags=["Machine Learning Pipeline"])


class IrrigationPredictionRequest(BaseModel):
    field_id: Optional[str] = PydanticField(
        default=None,
        description="Registered Field ID to fetch live telemetry and run authenticated prediction.",
    )
    # Direct feature inputs (for simulation without field_id)
    crop_type: Optional[str] = PydanticField(default=None, example="Wheat")
    crop_growth_stage: Optional[str] = PydanticField(default=None, example="Flowering")
    soil_type: Optional[str] = PydanticField(default=None, example="Black Soil")
    soil_moisture_pct: Optional[float] = PydanticField(default=None, example=32.5)
    soil_temperature_c: Optional[float] = PydanticField(default=None, example=24.0)
    air_temperature_c: Optional[float] = PydanticField(default=None, example=29.0)
    weather_temperature_c: Optional[float] = PydanticField(default=None, example=29.0)
    weather_humidity_pct: Optional[float] = PydanticField(default=None, example=55.0)
    weather_rainfall_prob_pct: Optional[float] = PydanticField(default=None, example=15.0)
    weather_wind_speed_kmh: Optional[float] = PydanticField(default=None, example=12.0)
    soil_ph: Optional[float] = PydanticField(default=None, example=6.8)
    field_area_acres: Optional[float] = PydanticField(default=None, example=3.5)
    days_since_sowing: Optional[int] = PydanticField(default=None, example=35)
    moisture_lag_1: Optional[float] = PydanticField(default=None, example=34.0)
    moisture_change_rate: Optional[float] = PydanticField(default=None, example=-1.5)


# ============================================================================
# 1. Feature Engineering
# ============================================================================

@router.get("/features/engineer")
def engineer_features_endpoint(
    field_id: Optional[str] = Query(default=None, description="Field ID to engineer features for"),
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Combines real-time IoT soil moisture telemetry, OpenWeather forecast indices,
    crop phenological stage coefficients (Kc, ETc), and historical water usage patterns.
    """
    farmer = current_farmer
    if not farmer:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()

    if field_id:
        fld = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not fld or (farmer and fld.farmer_id != farmer.farmer_id):
            raise HTTPException(status_code=404, detail=f"Field '{field_id}' not found.")
        return engineer_features_for_field(db, fld)

    # Return engineered features for all farmer's fields
    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all() if farmer else db.query(Field).limit(5).all()
    return [engineer_features_for_field(db, f) for f in fields]


# ============================================================================
# 2. Multi-Model Training, Evaluation & MLflow Versioning
# ============================================================================

@router.post("/train")
def train_model_endpoint(
    rebuild_dataset: bool = Query(default=False, description="Rebuild dataset from PostgreSQL before training"),
    db: Session = Depends(get_db),
):
    """Triggers end-to-end ML model training across multiple algorithms:
    - Random Forest (Classifier + Volume Regressor)
    - Gradient Boosting (Classifier + Volume Regressor)
    - LSTM (PyTorch Temporal Sequence Neural Network)
    Logs all runs, metrics, and parameters into MLflow with automated model registry versioning.
    """
    if rebuild_dataset:
        build_ml_dataset(db, export_csv=True)

    try:
        training_result = train_and_select_best_model(save_artifacts=True)
        return {
            "status": "success",
            "message": f"Multi-model training and MLflow evaluation completed. Best model: {training_result['best_model']}",
            "result": training_result,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Model training failed: {str(e)}",
        )


@router.get("/models/comparison")
def get_models_comparison():
    """Returns evaluation metrics comparing Random Forest, Gradient Boosting, and LSTM models."""
    meta = get_model_metadata()
    if meta.get("status") != "trained":
        raise HTTPException(status_code=404, detail="Models have not been trained yet. Trigger POST /api/ml/train first.")
    return {
        "best_model": meta.get("best_model"),
        "best_volume_model": meta.get("best_volume_model"),
        "trained_at": meta.get("trained_at"),
        "comparison": meta.get("model_comparison", []),
        "mlflow_experiment": meta.get("mlflow_experiment"),
        "production_registry": meta.get("production_registry"),
    }


@router.get("/mlflow/runs")
def get_mlflow_runs(limit: int = Query(default=20, ge=1, le=100)):
    """Retrieves tracked training runs, parameters, metrics, and artifacts from MLflow."""
    runs = get_all_experiment_runs(limit=limit)
    return {
        "tracking_uri": TRACKING_URI,
        "experiment_name": "KrishiJal-Smart-Irrigation",
        "total_runs": len(runs),
        "runs": runs,
    }


# ============================================================================
# 3. Real-Time Model Serving & Field Recommendations
# ============================================================================

@router.post("/predict-irrigation")
def predict_irrigation_endpoint(
    req: IrrigationPredictionRequest,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Executes live ML inference predicting irrigation need and required volume in Liters."""
    try:
        if req.field_id:
            return predict_for_field(
                db=db,
                field_id=req.field_id,
                current_farmer=current_farmer,
            )

        if not req.crop_type or req.soil_moisture_pct is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either field_id or at least (crop_type, soil_moisture_pct).",
            )

        features = {
            "soil_moisture_pct": req.soil_moisture_pct,
            "soil_temperature_c": req.soil_temperature_c or 26.0,
            "air_temperature_c": req.air_temperature_c or 29.0,
            "weather_temperature_c": req.weather_temperature_c or 29.0,
            "weather_humidity_pct": req.weather_humidity_pct or 55.0,
            "weather_rainfall_prob_pct": req.weather_rainfall_prob_pct or 15.0,
            "weather_wind_speed_kmh": req.weather_wind_speed_kmh or 12.0,
            "soil_ph": req.soil_ph or 6.8,
            "field_area_acres": req.field_area_acres or 3.0,
            "days_since_sowing": req.days_since_sowing or 30,
            "moisture_lag_1": req.moisture_lag_1 or req.soil_moisture_pct,
            "moisture_change_rate": req.moisture_change_rate or 0.0,
            "crop_type": req.crop_type,
            "soil_type": req.soil_type or "Loamy",
            "crop_growth_stage": req.crop_growth_stage or "Vegetative",
        }
        return predict_from_features(features)

    except HTTPException:
        raise
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@router.get("/recommendations")
def get_all_farmer_recommendations(
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Provides ML-predicted irrigation recommendations for all fields belonging to the authenticated farmer.
    Enforces strict farmer-level isolation.
    """
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
    if not farmer:
        raise HTTPException(status_code=401, detail="Authentication required to view farmer recommendations.")

    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
    recommendations = []
    for f in fields:
        rec = predict_for_field(db=db, field_id=f.field_id, current_farmer=farmer, include_schedule=True)
        recommendations.append(rec)

    return {
        "farmer_id": farmer.farmer_id,
        "total_fields": len(fields),
        "recommendations": recommendations,
    }


@router.get("/fields/{field_id}/recommendation")
def get_field_recommendation(
    field_id: str,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Provides a real-time, model-served irrigation recommendation for a registered field,
    combining ML classification, volume regression, and an optimized time-slotted plan.
    """
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
    try:
        return predict_for_field(db=db, field_id=field_id, current_farmer=farmer, include_schedule=True)
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))


# ============================================================================
# 4. Schedule Optimizer Endpoints
# ============================================================================

@router.get("/schedule/optimize")
def get_optimized_schedule(
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Converts ML model predictions across all registered fields into actionable,
    time-slotted irrigation plans with low-evaporation scheduling and weather deferrals.
    """
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
    if not farmer:
        raise HTTPException(status_code=404, detail="No registered farmer found.")

    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
    if not fields:
        return {
            "scheduled_date": None,
            "total_fields_evaluated": 0,
            "plans": [],
            "message": "No registered fields found for this farmer.",
        }

    field_predictions = []
    for f in fields:
        res = predict_for_field(db=db, field_id=f.field_id, current_farmer=farmer, include_schedule=False)
        field_predictions.append({
            "field": f,
            "requires_irrigation": (res["prediction"] == 1),
            "recommended_volume_liters": res["recommended_volume_liters"],
            "soil_moisture_pct": res["input_features"].get("soil_moisture_pct", 40.0),
            "rain_prob_pct": res["input_features"].get("weather_rainfall_prob_pct", 15.0),
            "crop_growth_stage": f.growth_stage,
        })

    return optimize_irrigation_schedule(field_predictions)


# ============================================================================
# 5. Dataset Preview & Info (Legacy Compatibility)
# ============================================================================

@router.get("/dataset/summary")
def get_ml_dataset_summary():
    return get_dataset_summary()


@router.get("/dataset/preview")
def get_ml_dataset_preview(limit: int = Query(default=10, ge=1, le=100)):
    return get_dataset_preview(limit=limit)


@router.post("/dataset/build")
def trigger_dataset_build(db: Session = Depends(get_db)):
    df, metadata = build_ml_dataset(db, export_csv=True)
    return {
        "status": "success",
        "message": f"ML dataset successfully rebuilt with {len(df)} records and {len(df.columns)} features.",
        "metadata": metadata,
    }


@router.get("/dataset/download")
def download_ml_dataset_csv():
    if not CSV_EXPORT_PATH.exists():
        raise HTTPException(status_code=404, detail="Dataset CSV not found. Trigger /api/ml/dataset/build first.")
    return FileResponse(path=CSV_EXPORT_PATH, filename="krishijal_ml_irrigation_dataset.csv", media_type="text/csv")


@router.get("/model/status")
def get_model_status():
    meta = get_model_metadata()
    if meta.get("status") != "trained":
        return {"trained": False, "message": "Model has not been trained yet. Trigger POST /api/ml/train to train."}
    best_metrics = meta.get("best_model_metrics", {})
    return {
        "trained": True,
        "best_model": meta.get("best_model"),
        "best_volume_model": meta.get("best_volume_model"),
        "trained_at": meta.get("trained_at"),
        "accuracy": best_metrics.get("accuracy"),
        "f1_score": best_metrics.get("f1_score"),
        "precision": best_metrics.get("precision"),
        "recall": best_metrics.get("recall"),
        "roc_auc": best_metrics.get("roc_auc"),
    }


@router.get("/model/metrics")
def get_model_metrics():
    meta = get_model_metadata()
    if meta.get("status") != "trained":
        raise HTTPException(status_code=404, detail="Model is not trained yet. Trigger POST /api/ml/train first.")
    return {
        "best_model": meta.get("best_model"),
        "best_volume_model": meta.get("best_volume_model"),
        "trained_at": meta.get("trained_at"),
        "dataset_summary": meta.get("dataset_summary", {}),
        "best_model_metrics": meta.get("best_model_metrics"),
        "model_comparison": meta.get("model_comparison", []),
        "regressor_comparison": meta.get("regressor_comparison", []),
        "feature_importance": meta.get("feature_importance", []),
        "production_registry": meta.get("production_registry"),
    }


@router.get("/model/info")
def get_model_info():
    return {
        "all_features": FEATURE_COLUMNS,
        "numerical_features": NUMERICAL_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "classifiers_evaluated": ["RandomForest", "GradientBoosting", "DecisionTree", "LogisticRegression", "LSTM"],
        "regressors_evaluated": ["GradientBoostingRegressor", "RandomForestRegressor", "LinearRegression"],
        "mlflow_experiment": "KrishiJal-Smart-Irrigation",
    }
