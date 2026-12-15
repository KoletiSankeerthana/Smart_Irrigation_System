"""Machine Learning API routes for KrishiJal Smart Irrigation System.

Provides:
1. Feature Engineering (soil moisture, weather forecast, crop growth stage, historical water usage patterns).
2. Multi-Model Training & Evaluation (Random Forest, Gradient Boosting, PyTorch LSTM).
3. Schedule Optimizer (converts model outputs into actionable, time-slotted irrigation plans).
4. Real-time Model Serving API for registered fields with farmer authentication & isolation.
5. Full MLflow Experiment Tracking & Model Registry Versioning APIs.
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
import json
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
from app.ml.feature_engineering import FEATURE_GROUPS, engineer_features_for_field
from app.ml.train_model import TRAINING_HISTORY_PATH, train_and_select_best_model
from app.ml.predict import (
    get_artifact_status,
    get_model_metadata,
    predict_from_features,
    predict_for_field,
    reload_models,
)
from app.ml.schedule_optimizer import optimize_irrigation_schedule
from app.ml.mlflow_tracker import (
    ALL_EXPERIMENTS,
    TRACKING_URI,
    archive_model_version,
    get_all_experiment_runs,
    get_current_production_models,
    get_run_details,
    list_experiments,
    list_registered_model_versions,
    promote_model_version,
)
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.services.weather_service import WeatherService
from app.utils.auth_dependency import get_current_farmer, get_optional_current_farmer

router = APIRouter(prefix="/api/ml", tags=["Machine Learning Pipeline"])


class IrrigationPredictionRequest(BaseModel):
    field_id: Optional[str] = PydanticField(
        default=None,
        description="Registered Field ID to fetch live telemetry and run authenticated prediction.",
    )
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


class ModelLifecycleRequest(BaseModel):
    model_name: str = PydanticField(..., description="Registered model name in MLflow Registry")
    version: str = PydanticField(..., description="Target model version number")
    force: bool = PydanticField(default=False, description="Allow overriding performance regression guard")


# ============================================================================
# 1. Feature Engineering
# ============================================================================

@router.get("/features/engineer")
async def engineer_features_endpoint(
    field_id: Optional[str] = Query(default=None, description="Field ID to engineer features for"),
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Combines real-time IoT soil moisture telemetry, live weather forecast indices,
    crop phenological stage coefficients (Kc, ETc), and historical water usage patterns.
    """
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()

    if field_id:
        fld = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not fld or (farmer and fld.farmer_id != farmer.farmer_id):
            raise HTTPException(status_code=404, detail=f"Field '{field_id}' not found.")
        latest_w = await WeatherService.ensure_fresh_weather_for_field(db, fld)
        return engineer_features_for_field(db, fld, latest_weather=latest_w)

    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all() if farmer else db.query(Field).limit(5).all()
    results = []
    for f in fields:
        latest_w = await WeatherService.ensure_fresh_weather_for_field(db, f)
        results.append(engineer_features_for_field(db, f, latest_weather=latest_w))
    return results


# ============================================================================
# 2. Multi-Model Training, Evaluation & MLflow Versioning
# ============================================================================

@router.post("/train")
def train_model_endpoint(
    rebuild_dataset: bool = Query(default=False, description="Rebuild dataset from PostgreSQL before training"),
    db: Session = Depends(get_db),
):
    """Triggers end-to-end ML model training across Random Forest, Gradient Boosting, and PyTorch LSTM,
    logs runs & artifacts to MLflow, registers versions, and reloads serving pipelines.
    """
    if rebuild_dataset:
        build_ml_dataset(db, export_csv=True)

    try:
        training_result = train_and_select_best_model(save_artifacts=True)
        reload_models()
        return {
            "status": "success",
            "message": f"Multi-model training and MLflow tracking completed. Champion: {training_result['best_model']}",
            "result": training_result,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Model training failed: {str(e)}",
        )


@router.get("/models/comparison")
def get_models_comparison():
    meta = get_model_metadata()
    if meta.get("status") != "trained":
        raise HTTPException(status_code=404, detail="Models have not been trained yet. Trigger POST /api/ml/train first.")
    return {
        "best_model": meta.get("best_model"),
        "best_volume_model": meta.get("best_volume_model"),
        "trained_at": meta.get("trained_at"),
        "training_started_at": meta.get("training_started_at"),
        "training_completed_at": meta.get("training_completed_at"),
        "comparison": meta.get("model_comparison", []),
        "regressor_comparison": meta.get("regressor_comparison", []),
        "mlflow_experiment": meta.get("mlflow_experiment"),
        "production_registry": meta.get("production_registry"),
    }


# ============================================================================
# 2B. MLflow Experiment Tracking & Model Registry Endpoints
# ============================================================================

@router.get("/mlflow/experiments")
def get_mlflow_experiments():
    """Lists all KrishiJal MLflow experiments and run counts."""
    experiments = list_experiments()
    return {
        "tracking_uri": TRACKING_URI,
        "experiments": experiments,
        "default_experiments": ALL_EXPERIMENTS,
    }


@router.get("/mlflow/runs")
def get_mlflow_runs(
    limit: int = Query(default=30, ge=1, le=100),
    experiment_name: Optional[str] = Query(default=None),
):
    """Retrieves tracked training runs, parameters, metrics, and artifacts from MLflow."""
    runs = get_all_experiment_runs(limit=limit, experiment_name=experiment_name)
    return {
        "tracking_uri": TRACKING_URI,
        "experiment_name": experiment_name or "All Experiments",
        "experiments": list_experiments(),
        "total_runs": len(runs),
        "runs": runs,
    }


@router.get("/mlflow/runs/compare")
def compare_mlflow_runs(
    run_ids: str = Query(..., description="Comma-separated MLflow run IDs to compare"),
):
    """Compares parameters and metrics across selected MLflow runs."""
    ids = [r.strip() for r in run_ids.split(",") if r.strip()]
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="Provide at least two comma-separated run IDs to compare.")
    compared = []
    for rid in ids:
        try:
            compared.append(get_run_details(rid))
        except Exception as e:
            raise HTTPException(status_code=404, detail=f"Run '{rid}' not found: {e}")
    return {"compared_count": len(compared), "runs": compared}


@router.get("/mlflow/runs/{run_id}")
def get_mlflow_run_detail(run_id: str):
    """Retrieves detailed parameters, metrics, tags, and artifact list for a single MLflow run."""
    try:
        return get_run_details(run_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"MLflow run '{run_id}' not found: {e}")


@router.get("/mlflow/models")
def get_mlflow_registered_models():
    """Lists all registered MLflow models and their Candidate/Production/Archived versions."""
    models = list_registered_model_versions()
    return {
        "tracking_uri": TRACKING_URI,
        "models": models,
        "production": get_current_production_models(),
    }


@router.get("/mlflow/models/production")
def get_mlflow_production_models():
    """Retrieves the currently promoted Production model versions."""
    return get_current_production_models()


@router.post("/mlflow/models/promote")
def promote_mlflow_model(
    payload: ModelLifecycleRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Promotes a Candidate/Archived model version to Production (requires authenticated authorization)."""
    try:
        result = promote_model_version(
            registered_name=payload.model_name.strip(),
            version=payload.version.strip(),
            force=payload.force,
        )
        result["authorized_by"] = current_farmer.farmer_name
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Promotion failed: {e}")


@router.post("/mlflow/models/archive")
def archive_mlflow_model(
    payload: ModelLifecycleRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Archives a non-production model version (requires authenticated authorization)."""
    try:
        result = archive_model_version(
            registered_name=payload.model_name.strip(),
            version=payload.version.strip(),
        )
        result["authorized_by"] = current_farmer.farmer_name
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Archiving failed: {e}")


# ============================================================================
# 3. Real-Time Model Serving & Field Recommendations
# ============================================================================

@router.post("/predict-irrigation")
async def predict_irrigation_endpoint(
    req: IrrigationPredictionRequest,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Executes live ML inference predicting irrigation need and required volume in Liters."""
    try:
        if req.field_id:
            fld = db.query(Field).filter(Field.field_id == req.field_id.strip()).first()
            if fld and (current_farmer is None or fld.farmer_id == current_farmer.farmer_id):
                await WeatherService.ensure_fresh_weather_for_field(db, fld)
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

        payload_dict = req.model_dump(exclude_none=True)
        return predict_from_features(payload_dict)

    except HTTPException:
        raise
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@router.get("/recommendations")
async def get_all_farmer_recommendations(
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
    if not farmer:
        raise HTTPException(status_code=401, detail="Authentication required to view farmer recommendations.")

    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
    recommendations = []
    for f in fields:
        await WeatherService.ensure_fresh_weather_for_field(db, f)
        rec = predict_for_field(db=db, field_id=f.field_id, current_farmer=farmer, include_schedule=True)
        recommendations.append(rec)

    return {
        "farmer_id": farmer.farmer_id,
        "total_fields": len(fields),
        "recommendations": recommendations,
    }


@router.get("/fields/{field_id}/recommendation")
async def get_field_recommendation(
    field_id: str,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
    try:
        fld = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if fld and (farmer is None or fld.farmer_id == farmer.farmer_id):
            await WeatherService.ensure_fresh_weather_for_field(db, fld)
        return predict_for_field(db=db, field_id=field_id, current_farmer=farmer, include_schedule=True)
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))


# ============================================================================
# 4. Schedule Optimizer Endpoints
# ============================================================================

@router.get("/schedule/optimize")
async def get_optimized_schedule(
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Converts ML model predictions across all registered fields into actionable,
    time-slotted irrigation plans with low-evaporation scheduling, weather deferrals,
    overwatering guards, and duplicate schedule prevention.
    """
    farmer = current_farmer or db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
    if not farmer:
        raise HTTPException(status_code=404, detail="No registered farmer found.")

    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).order_by(Field.field_id.asc()).all()
    if not fields:
        return {
            "scheduled_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_fields_evaluated": 0,
            "fields_requiring_water": 0,
            "total_water_volume_liters": 0.0,
            "water_conserved_via_weather_liters": 0.0,
            "plans": [],
            "message": "No registered fields found for this farmer.",
        }

    # Duplicate schedule prevention: check irrigation events within last 6 hours
    six_hours_ago = datetime.now(timezone.utc) - timedelta(hours=6)
    recent_rows = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.farmer_id == farmer.farmer_id,
            IrrigationHistory.started_at >= six_hours_ago,
            IrrigationHistory.status.in_(["Running", "Completed", "Starting"]),
        )
        .all()
    )
    active_valve_ids = {r.field_id for r in recent_rows if r.status in ("Running", "Starting")}
    recently_irrigated_ids = {r.field_id for r in recent_rows if r.status == "Completed"}

    field_predictions = []
    for f in fields:
        await WeatherService.ensure_fresh_weather_for_field(db, f)
        res = predict_for_field(db=db, field_id=f.field_id, current_farmer=farmer, include_schedule=False)
        feats = res.get("input_features") or {}
        field_predictions.append({
            "field": f,
            "requires_irrigation": res.get("irrigation_required", res.get("prediction") == 1),
            "recommended_volume_liters": res.get("predicted_water_quantity_liters"),
            "ml_predicted_volume_liters": res.get("ml_predicted_volume_liters"),
            "actual_recorded_water_7d_liters": res.get("actual_recorded_water_7d_liters"),
            "irrigation_frequency_7d": feats.get("irrigation_frequency_7d", 0),
            "soil_moisture_pct": feats.get("actual_soil_moisture_pct"),
            "min_threshold_pct": feats.get("min_threshold_pct"),
            "max_threshold_pct": feats.get("max_threshold_pct"),
            "rain_prob_pct": feats.get("weather_rainfall_prob_pct") if feats.get("has_weather_data") else None,
            "expected_precipitation_mm": feats.get("expected_precipitation_mm") if feats.get("has_weather_data") else None,
            "temperature_c": feats.get("weather_temperature_c") if feats.get("has_weather_data") else None,
            "et0_mm": feats.get("reference_evapotranspiration_et0_mm"),
            "etc_mm": feats.get("crop_evapotranspiration_etc_mm"),
            "weather_consideration": res.get("weather_consideration"),
            "has_weather_data": feats.get("has_weather_data", False),
            "insufficient_data": res.get("insufficient_data", False),
            "insufficient_reasons": res.get("insufficient_reasons", []),
            "reading_is_stale": res.get("reading_is_stale", False),
            "reading_age_hours": res.get("reading_age_hours"),
            "reading_timestamp": res.get("reading_timestamp"),
            "reading_is_simulated": res.get("reading_is_simulated"),
            "input_freshness": res.get("input_freshness", "unknown"),
            "crop_growth_stage": f.growth_stage,
            "model_used": res.get("model_used", "AgronomicRuleEngine"),
            "model_version": res.get("model_version"),
            "ml_available": res.get("ml_available", False),
            "confidence_pct": res.get("confidence_pct"),
            "fallback_reason": res.get("fallback_reason"),
            "prediction_timestamp": res.get("prediction_timestamp"),
        })

    return optimize_irrigation_schedule(
        field_predictions,
        recently_irrigated_field_ids=recently_irrigated_ids,
        active_valve_field_ids=active_valve_ids,
    )


# ============================================================================
# 5. Dataset & Model Metadata Endpoints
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
    artifacts = get_artifact_status()
    if meta.get("status") != "trained":
        return {
            "trained": False,
            "artifacts": artifacts,
            "message": "Model has not been trained yet. Trigger POST /api/ml/train to train.",
        }
    best_metrics = meta.get("best_model_metrics", {})
    prod_reg = meta.get("production_registry") or {}
    return {
        "trained": True,
        "best_model": meta.get("best_model"),
        "best_volume_model": meta.get("best_volume_model"),
        "model_version": prod_reg.get("version", "1"),
        "trained_at": meta.get("trained_at"),
        "training_started_at": meta.get("training_started_at"),
        "training_completed_at": meta.get("training_completed_at"),
        "duration_seconds": meta.get("duration_seconds"),
        "accuracy": best_metrics.get("accuracy"),
        "f1_score": best_metrics.get("f1_score"),
        "precision": best_metrics.get("precision"),
        "recall": best_metrics.get("recall"),
        "roc_auc": best_metrics.get("roc_auc"),
        "artifacts": artifacts,
    }


@router.get("/model/metrics")
def get_model_metrics():
    meta = get_model_metadata()
    if meta.get("status") != "trained":
        raise HTTPException(status_code=404, detail="Model is not trained yet. Trigger POST /api/ml/train first.")
    training_history = []
    if TRAINING_HISTORY_PATH.exists():
        try:
            training_history = json.loads(TRAINING_HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            training_history = []

    return {
        "best_model": meta.get("best_model"),
        "best_volume_model": meta.get("best_volume_model"),
        "trained_at": meta.get("trained_at"),
        "training_started_at": meta.get("training_started_at"),
        "training_completed_at": meta.get("training_completed_at"),
        "duration_seconds": meta.get("duration_seconds"),
        "model_selection_explanation": meta.get("model_selection_explanation"),
        "dataset_summary": meta.get("dataset_summary", {}),
        "features": meta.get("features", {}),
        "best_model_metrics": meta.get("best_model_metrics"),
        "best_volume_metrics": meta.get("best_volume_metrics", {}),
        "model_comparison": meta.get("model_comparison", []),
        "regressor_comparison": meta.get("regressor_comparison", []),
        "feature_importance": meta.get("feature_importance", []),
        "production_registry": meta.get("production_registry"),
        "volume_registry": meta.get("volume_registry"),
        "artifact_availability": meta.get("artifact_availability", get_artifact_status()),
        "training_history": training_history,
        "lstm_limitations": meta.get("lstm_limitations"),
        "target_variables": meta.get("target_variables"),
    }


@router.get("/model/info")
def get_model_info():
    return {
        "all_features": FEATURE_COLUMNS,
        "numerical_features": NUMERICAL_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "feature_groups": FEATURE_GROUPS,
        "classifiers_evaluated": ["RandomForest", "GradientBoosting", "DecisionTree", "LogisticRegression", "LSTM"],
        "regressors_evaluated": ["GradientBoostingRegressor", "RandomForestRegressor", "LinearRegression"],
        "mlflow_experiments": ALL_EXPERIMENTS,
        "artifacts": get_artifact_status(),
    }
