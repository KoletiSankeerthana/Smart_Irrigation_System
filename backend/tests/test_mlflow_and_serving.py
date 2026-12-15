import os
import sys

# Ensure backend package root is importable
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.ml.predict import preload_models, get_artifact_status

client = TestClient(app)
DEMO_AUTH_HEADERS = {"Authorization": "Bearer demo-token-frm-001"}


def test_preload_models_and_artifact_status():
    """Verify startup preloading populates artifact diagnostics cleanly."""
    status = preload_models()
    assert isinstance(status, dict)
    assert status["classifier_exists_on_disk"] is True
    assert status["volume_regressor_exists_on_disk"] is True
    assert status["preprocessor_exists_on_disk"] is True

    fetched = get_artifact_status()
    assert fetched["classifier_loaded"] is True
    assert fetched["volume_regressor_loaded"] is True
    assert fetched["preprocessor_loaded"] is True
    assert fetched["errors"] == {}


def test_engineered_features_endpoint():
    """Verify /api/ml/features/engineer returns computed features across all 4 domains."""
    resp = client.get("/api/ml/features/engineer", params={"field_id": "fld-01"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["field_id"] == "fld-01"
    for expected_key in (
        "soil_moisture_pct",
        "moisture_lag_1",
        "moisture_change_rate",
        "weather_temperature_c",
        "vapor_pressure_deficit_kpa",
        "reference_evapotranspiration_et0_mm",
        "crop_coefficient_kc",
        "crop_evapotranspiration_etc_mm",
        "water_usage_3d_rolling_liters",
        "water_usage_7d_rolling_liters",
        "average_water_consumption_liters",
        "total_water_usage_liters",
    ):
        assert expected_key in data, f"Missing engineered feature: {expected_key}"


def test_model_info_and_status_endpoints():
    """Verify /api/ml/model/info and /api/ml/model/status expose full feature metadata and artifacts."""
    info_resp = client.get("/api/ml/model/info")
    assert info_resp.status_code == 200, info_resp.text
    info = info_resp.json()
    assert len(info["all_features"]) >= 30
    assert len(info["mlflow_experiments"]) == 3
    for req_group in ("soil_moisture", "weather_forecast", "crop_growth_stage", "historical_water_usage"):
        assert req_group in info["feature_groups"]
    assert info["artifacts"]["classifier_loaded"] is True

    status_resp = client.get("/api/ml/model/status")
    assert status_resp.status_code == 200, status_resp.text
    status = status_resp.json()
    assert status["trained"] is True
    assert status["best_model"]
    assert status["artifacts"]["preprocessor_loaded"] is True


def test_schedule_optimizer_enriched_contract():
    """Verify /api/ml/schedule/optimize returns full actionable schedule fields and safety guards."""
    resp = client.get("/api/ml/schedule/optimize")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "plans" in data
    assert len(data["plans"]) >= 1
    first = data["plans"][0]
    for required_key in (
        "field_id",
        "field_name",
        "crop_type",
        "growth_stage",
        "current_soil_moisture",
        "irrigation_required",
        "volume_liters",
        "duration_minutes",
        "time_slot",
        "recommended_start_time",
        "weather_consideration",
        "model_used",
        "model_version",
        "generated_at",
        "overwatering_prevented",
        "duplicate_prevented",
    ):
        assert required_key in first, f"Missing key in schedule item: {required_key}"


def test_mlflow_experiments_runs_and_comparison():
    """Verify MLflow experiment, run listing, run detail, and side-by-side comparison endpoints."""
    exp_resp = client.get("/api/ml/mlflow/experiments")
    assert exp_resp.status_code == 200, exp_resp.text
    exp_data = exp_resp.json()
    exp_names = {e["name"] for e in exp_data["experiments"]}
    assert "KrishiJal_Irrigation_Classification" in exp_names
    assert "KrishiJal_Irrigation_Volume" in exp_names
    assert "KrishiJal_Irrigation_LSTM" in exp_names

    runs_resp = client.get("/api/ml/mlflow/runs", params={"limit": 10})
    assert runs_resp.status_code == 200, runs_resp.text
    runs = runs_resp.json()["runs"]
    assert len(runs) >= 2

    run_id_1 = runs[0]["run_id"]
    run_id_2 = runs[1]["run_id"]

    detail_resp = client.get(f"/api/ml/mlflow/runs/{run_id_1}")
    assert detail_resp.status_code == 200, detail_resp.text
    detail = detail_resp.json()
    assert detail["run_id"] == run_id_1
    assert "metrics" in detail
    assert "parameters" in detail
    assert "artifacts" in detail

    cmp_resp = client.get(
        "/api/ml/mlflow/runs/compare",
        params={"run_ids": f"{run_id_1},{run_id_2}"},
    )
    assert cmp_resp.status_code == 200, cmp_resp.text
    cmp_data = cmp_resp.json()
    assert cmp_data["compared_count"] == 2
    assert len(cmp_data["runs"]) == 2


def test_mlflow_models_registry_and_auth_promotion():
    """Verify MLflow registered models listing and authenticated promote/archive guards."""
    models_resp = client.get("/api/ml/mlflow/models")
    assert models_resp.status_code == 200, models_resp.text
    models_data = models_resp.json()
    model_names = {m["name"] for m in models_data["models"]}
    assert "KrishiJal_Irrigation_Classifier" in model_names

    prod_resp = client.get("/api/ml/mlflow/models/production")
    assert prod_resp.status_code == 200, prod_resp.text
    assert "production_models" in prod_resp.json()

    target_model = next(m for m in models_data["models"] if m["versions"])
    latest_version = str(target_model["versions"][0]["version"])
    payload = {"model_name": target_model["name"], "version": latest_version}

    # Unauthenticated mutation must return 401
    unauth_resp = client.post("/api/ml/mlflow/models/promote", json=payload)
    assert unauth_resp.status_code == 401

    # Authenticated promotion must succeed
    auth_resp = client.post("/api/ml/mlflow/models/promote", json=payload, headers=DEMO_AUTH_HEADERS)
    assert auth_resp.status_code == 200, auth_resp.text
    assert auth_resp.json()["status"] in ("promoted", "already_production")
