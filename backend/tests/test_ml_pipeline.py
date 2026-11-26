"""
Comprehensive unit and integration tests for KrishiJal ML Pipeline.
Tests data preprocessing, multi-model training, model persistence, evaluation metrics,
and predictive inference endpoints.
"""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml.dataset_loader import (
    FEATURE_COLUMNS,
    NUMERICAL_FEATURES,
    CATEGORICAL_FEATURES,
    load_dataset,
    get_train_test_splits,
)
from app.ml.train_model import (
    MODEL_SAVE_PATH,
    METADATA_SAVE_PATH,
    train_and_select_best_model,
)
from app.ml.predict import (
    predict_from_features,
    get_model_metadata,
)

client = TestClient(app)


def test_dataset_loader():
    """Verifies that dataset loader parses features, handles types, and removes nulls."""
    X, y, meta = load_dataset()
    assert len(X) > 50, f"Expected >50 records, got {len(X)}"
    assert len(y) == len(X)
    assert set(FEATURE_COLUMNS).issubset(set(X.columns))
    assert X[NUMERICAL_FEATURES].isnull().sum().sum() == 0
    assert X[CATEGORICAL_FEATURES].isnull().sum().sum() == 0
    assert set(y.unique()).issubset({0, 1})


def test_train_test_splits():
    """Verifies stratified train/test split maintains target ratios."""
    X, y, _ = load_dataset()
    X_train, X_test, y_train, y_test = get_train_test_splits(X, y, test_size=0.20, random_state=42)
    assert len(X_train) + len(X_test) == len(X)
    assert abs(len(X_test) - int(len(X) * 0.20)) <= 1
    assert 1 in y_train.values
    assert 0 in y_train.values


def test_multi_model_training_and_artifact_persistence():
    """Verifies that all 4 models train, evaluation metrics compute, and artifacts are saved."""
    meta = train_and_select_best_model(save_artifacts=True)
    assert meta["status"] == "trained"
    assert meta["best_model"] in ["DecisionTree", "RandomForest", "GradientBoosting", "LogisticRegression"]

    comparison = meta["model_comparison"]
    assert len(comparison) >= 4
    model_names = [m["model_name"] for m in comparison]
    assert "LogisticRegression" in model_names
    assert "DecisionTree" in model_names
    assert "RandomForest" in model_names
    assert "GradientBoosting" in model_names

    for m in comparison:
        assert 0.0 <= m["accuracy"] <= 1.0
        assert 0.0 <= m["precision"] <= 1.0
        assert 0.0 <= m["recall"] <= 1.0
        assert 0.0 <= m["f1_score"] <= 1.0
        assert 0.0 <= m["roc_auc"] <= 1.0

    assert MODEL_SAVE_PATH.exists()
    assert METADATA_SAVE_PATH.exists()


def test_ml_model_status_endpoint():
    """Verifies GET /api/ml/model/status returns trained model info."""
    res = client.get("/api/ml/model/status")
    assert res.status_code == 200
    data = res.json()
    assert data["trained"] is True
    assert data["best_model"] is not None
    assert 0.0 <= data["accuracy"] <= 1.0
    assert 0.0 <= data["f1_score"] <= 1.0


def test_ml_model_metrics_endpoint():
    """Verifies GET /api/ml/model/metrics returns detailed metrics, feature importances, and comparisons."""
    res = client.get("/api/ml/model/metrics")
    assert res.status_code == 200
    data = res.json()
    assert "best_model_metrics" in data
    assert "model_comparison" in data
    assert "feature_importance" in data
    assert len(data["model_comparison"]) >= 4
    assert len(data["feature_importance"]) > 0


def test_ml_model_info_endpoint():
    """Verifies GET /api/ml/model/info returns feature column lists and pipeline specs."""
    res = client.get("/api/ml/model/info")
    assert res.status_code == 200
    data = res.json()
    assert "all_features" in data
    assert "numerical_features" in data
    assert "categorical_features" in data
    assert len(data["all_features"]) == len(FEATURE_COLUMNS)
    assert "classifiers_evaluated" in data
    assert "regressors_evaluated" in data


def test_farmer_recommendations_endpoint():
    """Verifies GET /api/ml/recommendations returns field recommendations for authenticated farmer."""
    res = client.get("/api/ml/recommendations")
    assert res.status_code == 200
    data = res.json()
    assert "farmer_id" in data
    assert "total_fields" in data
    assert "recommendations" in data
    assert len(data["recommendations"]) > 0
    rec = data["recommendations"][0]
    assert "prediction" in rec
    assert "label" in rec
    assert "confidence_pct" in rec
    assert "recommended_volume_liters" in rec
    assert "explanation" in rec


def test_farmer_data_isolation():
    """Verifies strict farmer-level data isolation across distinct farmer accounts."""
    from app.database import SessionLocal
    from app.models.farmer import Farmer
    from app.models.field import Field
    from app.ml.predict import predict_for_field

    db = SessionLocal()
    try:
        # 1. Setup second farmer with unique mobile/email
        farmer_b = db.query(Farmer).filter(Farmer.farmer_id == "frm-test-iso").first()
        if not farmer_b:
            farmer_b = Farmer(
                farmer_id="frm-test-iso",
                farmer_name="Suresh Kumar",
                mobile_number="9999888877",
                email="iso.suresh@krishijal.test",
            )
            db.add(farmer_b)
            db.commit()

        field_b = db.query(Field).filter(Field.field_id == "fld-iso-02").first()
        if not field_b:
            field_b = Field(
                field_id="fld-iso-02",
                farmer_id="frm-test-iso",
                field_name="Suresh Sugarcane Basin",
                location="Mandya",
                state="Karnataka",
                district="Mandya",
                area_acres=2.5,
                soil_type="Clay",
                crop_type="Sugarcane",
                growth_stage="Vegetative",
            )
            db.add(field_b)
            db.commit()

        farmer_a = db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()

        # Farmer A predicting their own field (fld-01) -> SUCCESS
        res_a = predict_for_field(db, "fld-01", current_farmer=farmer_a)
        assert res_a["field_id"] == "fld-01"

        # Farmer B attempting to predict Farmer A's field (fld-01) -> ACCESS DENIED
        with pytest.raises(PermissionError) as exc_info:
            predict_for_field(db, "fld-01", current_farmer=farmer_b)
        assert "does not belong" in str(exc_info.value)

        # Farmer A attempting to predict Farmer B's field (fld-iso-02) -> ACCESS DENIED
        with pytest.raises(PermissionError) as exc_info:
            predict_for_field(db, "fld-iso-02", current_farmer=farmer_a)
        assert "does not belong" in str(exc_info.value)

        # Farmer B predicting their own field (fld-iso-02) -> SUCCESS
        res_b = predict_for_field(db, "fld-iso-02", current_farmer=farmer_b)
        assert res_b["field_id"] == "fld-iso-02"

    finally:
        # Cleanup isolated test records
        try:
            db.rollback()
            db.query(Field).filter(Field.field_id == "fld-iso-02").delete()
            db.query(Farmer).filter(Farmer.farmer_id == "frm-test-iso").delete()
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()


def test_direct_prediction_endpoint_low_moisture():
    """Verifies POST /api/ml/predict-irrigation recommends irrigation when soil moisture is depleted."""
    payload = {
        "crop_type": "Wheat",
        "soil_type": "Black Soil",
        "crop_growth_stage": "Flowering",
        "soil_moisture_pct": 22.0,
        "soil_temperature_c": 25.0,
        "air_temperature_c": 31.0,
        "weather_temperature_c": 31.0,
        "weather_humidity_pct": 45.0,
        "weather_rainfall_prob_pct": 10.0,
        "weather_wind_speed_kmh": 14.0,
        "soil_ph": 6.8,
        "field_area_acres": 4.0,
        "days_since_sowing": 45,
    }
    res = client.post("/api/ml/predict-irrigation", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["prediction"] == 1
    assert data["label"] == "Irrigation Required"
    assert data["confidence_pct"] >= 50.0
    assert "probabilities" in data
    assert "explanation" in data
    assert "key_factors" in data["explanation"]


def test_direct_prediction_endpoint_high_moisture():
    """Verifies POST /api/ml/predict-irrigation advises no irrigation when soil moisture is optimal."""
    payload = {
        "crop_type": "Rice",
        "soil_type": "Clay",
        "crop_growth_stage": "Vegetative",
        "soil_moisture_pct": 65.0,
        "soil_temperature_c": 26.0,
        "air_temperature_c": 28.0,
        "weather_temperature_c": 28.0,
        "weather_humidity_pct": 60.0,
        "weather_rainfall_prob_pct": 15.0,
        "weather_wind_speed_kmh": 10.0,
        "soil_ph": 7.0,
        "field_area_acres": 3.5,
        "days_since_sowing": 20,
    }
    res = client.post("/api/ml/predict-irrigation", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["prediction"] == 0
    assert data["label"] == "No Irrigation Needed"
    assert data["confidence_pct"] >= 50.0


def test_direct_prediction_missing_features_validation():
    """Verifies 400 status when payload lacks both field_id and direct crop/moisture values."""
    payload = {}
    res = client.post("/api/ml/predict-irrigation", json=payload)
    assert res.status_code == 400


def test_field_prediction_nonexistent_field():
    """Verifies 404 when requested field_id does not exist."""
    payload = {"field_id": "fld-nonexistent-99999"}
    res = client.post("/api/ml/predict-irrigation", json=payload)
    assert res.status_code == 404
