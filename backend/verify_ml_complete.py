"""
Complete Verification and Validation Suite for KrishiJal ML Engine.
Tests all 6 core testing categories:
1. Feature Engineering (Categories A, B, C, D)
2. Model Training & Evaluation (Random Forest, Gradient Boosting, PyTorch LSTM)
3. Live Field ML Inference
4. Schedule Optimization (Diurnal slotting, rain postponement, overwatering prevention)
5. FastAPI Serving, Authentication & Farmer Data Isolation
6. Frontend Artifact & Component Integrity
"""
import sys
import json
import requests
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def print_test_header(name: str):
    print(f"\n{BOLD}{CYAN}{'='*70}\n{name}\n{'='*70}{RESET}")


def run_test(desc: str, func):
    try:
        func()
        print(f"  [{GREEN}PASS{RESET}] {desc}")
        return True
    except AssertionError as ae:
        print(f"  [{RED}FAIL{RESET}] {desc}: {ae}")
        return False
    except Exception as e:
        print(f"  [{RED}ERROR{RESET}] {desc}: {e}")
        return False


def main():
    print(f"{BOLD}KRISHIJAL ML ENGINE END-TO-END VERIFICATION SUITE{RESET}")
    passed = 0
    total = 0

    # =========================================================================
    # TEST 1: FEATURE ENGINEERING
    # =========================================================================
    print_test_header("TEST 1: FEATURE ENGINEERING")

    def test_features_endpoint():
        res = requests.get(f"{BASE_URL}/api/ml/features/engineer?field_id=fld-01")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        f = res.json()
        # Category A: Soil Moisture
        assert "soil_moisture_pct" in f and "moisture_lag_1" in f and "moisture_change_rate" in f, "Missing Cat A features"
        assert "soil_moisture_min_window" in f and "soil_moisture_max_window" in f, "Missing Cat A window stats"
        # Category B: Weather Forecast
        assert "vapor_pressure_deficit_kpa" in f and "reference_evapotranspiration_et0_mm" in f, "Missing Cat B features"
        assert "weather_rainfall_prob_pct" in f, "Missing rainfall prob"
        # Category C: Crop Dynamics
        assert "crop_coefficient_kc" in f and "crop_evapotranspiration_etc_mm" in f, "Missing Cat C Kc/ETc"
        # Category D: Historical Water Usage
        assert "water_usage_3d_rolling_liters" in f and "water_usage_7d_rolling_liters" in f, "Missing Cat D usage"
        assert "hours_since_last_irrigation" in f and "previous_irrigation_volume_liters" in f, "Missing Cat D history"

    total += 1
    if run_test("All 4 feature categories generated dynamically (A: Moisture, B: Weather, C: Kc/ETc, D: History)", test_features_endpoint):
        passed += 1

    # =========================================================================
    # TEST 2: MODEL TRAINING & ARTIFACTS
    # =========================================================================
    print_test_header("TEST 2: MULTI-MODEL TRAINING & EVALUATION")

    def test_model_artifacts():
        saved_dir = Path("app/ml/saved_models")
        assert (saved_dir / "irrigation_model.joblib").exists(), "irrigation_model.joblib missing"
        assert (saved_dir / "irrigation_volume_model.joblib").exists(), "irrigation_volume_model.joblib missing"
        assert (saved_dir / "irrigation_lstm.pt").exists(), "irrigation_lstm.pt missing"
        assert (saved_dir / "model_metadata.json").exists(), "model_metadata.json missing"
        assert (saved_dir / "evaluation_metrics.json").exists(), "evaluation_metrics.json missing"

    total += 1
    if run_test("Model artifacts exist on disk (Random Forest, Gradient Boosting, PyTorch LSTM)", test_model_artifacts):
        passed += 1

    def test_evaluation_metrics():
        res = requests.get(f"{BASE_URL}/api/ml/model/metrics")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        data = res.json()
        assert data.get("best_model") in ["RandomForest", "GradientBoosting"], "Champion classifier not selected"
        assert data.get("best_volume_model") in ["RandomForestRegressor", "GradientBoostingRegressor"], "Volume regressor not selected"
        assert "lstm_limitations" in data, "LSTM limitations not documented"
        comp = {m["model_name"]: m for m in data.get("model_comparison", [])}
        assert "RandomForest" in comp and "GradientBoosting" in comp and "LSTM" in comp, "Missing model comparisons"

    total += 1
    if run_test("Model metrics endpoint returns genuine evaluation comparison & LSTM documentation", test_evaluation_metrics):
        passed += 1

    # =========================================================================
    # TEST 3: LIVE PREDICTION INFERENCE
    # =========================================================================
    print_test_header("TEST 3: LIVE FIELD ML INFERENCE")

    def test_live_prediction():
        res = requests.post(f"{BASE_URL}/api/ml/predict-irrigation", json={"field_id": "fld-01"})
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        pred = res.json()
        assert "irrigation_required" in pred, "irrigation_required missing"
        assert "predicted_water_quantity_liters" in pred, "predicted_water_quantity_liters missing"
        assert "recommended_start_time" in pred, "recommended_start_time missing"
        assert "model_used" in pred, "model_used missing"
        assert "explanation" in pred, "explanation missing"
        assert pred["crop_type"] == "Rice", f"Expected Rice, got {pred['crop_type']}"

    total += 1
    if run_test("Live telemetry inference on registered field fld-01 matches production schema", test_live_prediction):
        passed += 1

    # =========================================================================
    # TEST 4: SCHEDULE OPTIMIZATION
    # =========================================================================
    print_test_header("TEST 4: SCHEDULE OPTIMIZER & AGRONOMIC LOGIC")

    def test_schedule_optimizer():
        res = requests.get(f"{BASE_URL}/api/ml/schedule/optimize")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}"
        sched = res.json()
        assert "plans" in sched and len(sched["plans"]) > 0, "No schedule plans returned"
        assert "total_water_volume_liters" in sched, "total_water_volume_liters missing"
        assert "water_conserved_via_weather_liters" in sched, "water_conserved_via_weather_liters missing"

    total += 1
    if run_test("Schedule optimizer creates actionable diurnal plans across registered fields", test_schedule_optimizer):
        passed += 1

    def test_rain_deferral_and_overwatering():
        # Direct simulation with rain_prob >= 50%
        from app.ml.schedule_optimizer import optimize_irrigation_schedule
        test_case_rain = [{
            "field_id": "test-rain-01",
            "field_name": "Rain Test Field",
            "crop_type": "Wheat",
            "area_acres": 2.0,
            "requires_irrigation": True,
            "recommended_volume_liters": 8000.0,
            "soil_moisture_pct": 28.0,
            "rain_prob_pct": 75.0,
            "crop_growth_stage": "Flowering"
        }]
        out_rain = optimize_irrigation_schedule(test_case_rain)
        plan_rain = out_rain["plans"][0]
        assert plan_rain["action"] == "POSTPONED_RAIN_EXPECTED", f"Expected rain postponement, got {plan_rain['action']}"
        assert plan_rain["weather_deferral"] is True, "weather_deferral flag should be True"

        # Direct simulation with saturated soil
        test_case_sat = [{
            "field_id": "test-sat-01",
            "field_name": "Saturated Test Field",
            "crop_type": "Tomato",
            "area_acres": 1.5,
            "requires_irrigation": False,
            "recommended_volume_liters": 0.0,
            "soil_moisture_pct": 52.0,
            "rain_prob_pct": 10.0,
            "crop_growth_stage": "Fruiting"
        }]
        out_sat = optimize_irrigation_schedule(test_case_sat)
        plan_sat = out_sat["plans"][0]
        assert plan_sat["action"] == "MAINTAIN_CURRENT_SCHEDULE", f"Expected maintain schedule, got {plan_sat['action']}"
        assert "saturation" in plan_sat["reasoning"].lower() or "overwatering" in plan_sat["reasoning"].lower(), "Missing overwatering warning"

    total += 1
    if run_test("Rain-based postponement and overwatering prevention logic verified", test_rain_deferral_and_overwatering):
        passed += 1

    # =========================================================================
    # TEST 5: FASTAPI SECURITY & DATA ISOLATION
    # =========================================================================
    print_test_header("TEST 5: FASTAPI SECURITY & FARMER DATA ISOLATION")

    def test_invalid_field_id():
        res = requests.get(f"{BASE_URL}/api/ml/fields/invalid-nonexistent-field-id/recommendation")
        assert res.status_code == 404, f"Expected 404 for invalid field, got {res.status_code}"

    total += 1
    if run_test("Invalid field IDs correctly rejected with HTTP 404 Not Found", test_invalid_field_id):
        passed += 1

    def test_farmer_isolation():
        # Direct simulation of unauthorized farmer attempting to access another farmer's field
        from app.database import SessionLocal
        from app.models.farmer import Farmer
        from app.ml.predict import predict_for_field

        db = SessionLocal()
        try:
            unauthorized_farmer = Farmer(
                farmer_id="frm-unauthorized-999",
                farmer_name="Intruder",
                mobile_number="9999999999",
                email="intruder@test.com",
            )
            try:
                predict_for_field(db=db, field_id="fld-01", current_farmer=unauthorized_farmer)
                raise AssertionError("Should have raised PermissionError for unauthorized farmer!")
            except PermissionError:
                pass  # Successfully prevented data leakage
        finally:
            db.close()

    total += 1
    if run_test("Farmer data isolation enforced: unauthorized farmer cannot access other fields", test_farmer_isolation):
        passed += 1

    # =========================================================================
    # TEST 6: FRONTEND BUILD & INTEGRATION INTEGRITY
    # =========================================================================
    print_test_header("TEST 6: FRONTEND BUILD & INTEGRATION INTEGRITY")

    def test_frontend_files():
        root_dir = Path(__file__).resolve().parent.parent
        today_sched = (root_dir / "src/components/dashboard/TodayScheduleSection.tsx").read_text(encoding="utf-8")
        assert "Run Schedule Optimizer" in today_sched, "TodayScheduleSection missing Run Schedule Optimizer"
        assert "apiService.irrigation.getSchedules" in today_sched, "TodayScheduleSection missing live schedule call"
        api_svc = (root_dir / "src/lib/apiService.ts").read_text(encoding="utf-8")
        assert "getSchedules(): Promise<IrrigationSchedule[]>" in api_svc, "apiService missing getSchedules definition"
        ml_dataset = (root_dir / "src/components/dashboard/MlDatasetSection.tsx").read_text(encoding="utf-8")
        assert "Internship" not in ml_dataset, "Legacy internship badge still in MlDatasetSection"
        assert "MLFLOW EXPERIMENT TRACKING & REGISTRY" not in ml_dataset, "MLflow panel still in MlDatasetSection"

    total += 1
    if run_test("Frontend components verified: dynamic scheduling linked, legacy badges removed", test_frontend_files):
        passed += 1

    # =========================================================================
    # SUMMARY
    # =========================================================================
    print(f"\n{BOLD}{CYAN}{'='*70}{RESET}")
    if passed == total:
        print(f"{BOLD}{GREEN}ALL {passed}/{total} VERIFICATION TESTS PASSED SUCCESSFULLY!{RESET}")
    else:
        print(f"{BOLD}{RED}{total - passed}/{total} TESTS FAILED!{RESET}")
    print(f"{BOLD}{CYAN}{'='*70}{RESET}\n")

    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
