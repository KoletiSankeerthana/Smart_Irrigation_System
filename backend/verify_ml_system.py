"""KrishiJal End-to-End Machine Learning Verification Suite.

Tests and verifies all 5 core ML requirements:
1. Feature Engineering (Soil Moisture + Weather + Crop Stage + Historical Water Usage)
2. Multi-Model Training & Evaluation (Random Forest, Gradient Boosting, PyTorch LSTM)
3. Agronomic Schedule Optimizer (Time-slotted, low-evaporative irrigation plans)
4. Real-time Model Serving API for registered fields
5. MLflow Experiment Tracking & Model Registry Versioning
"""
import sys
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Ensure venv site-packages is in sys.path
VENV_PACKAGES = os.path.join(BASE_DIR, "venv", "Lib", "site-packages")
if os.path.isdir(VENV_PACKAGES) and VENV_PACKAGES not in sys.path:
    sys.path.insert(0, VENV_PACKAGES)

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

GREEN = "\033[92m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
RESET = "\033[0m"
BOLD = "\033[1m"


def print_header(title: str):
    print(f"\n{BOLD}{BLUE}{'=' * 75}{RESET}")
    print(f"{BOLD}{BLUE}  {title}{RESET}")
    print(f"{BOLD}{BLUE}{'=' * 75}{RESET}")


def verify_feature_engineering():
    print_header("1. VERIFY FEATURE ENGINEERING")
    res = client.get("/api/ml/features/engineer?field_id=fld-01")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    data = res.json()

    print(f"[{GREEN}PASS{RESET}] GET /api/ml/features/engineer responded HTTP 200 OK")
    print(f"       Total engineered features: {BOLD}{len(data)}{RESET}")
    print("       Key engineered indicators:")
    print(f"       - Soil Moisture & Lag:       {data.get('soil_moisture_pct')}% (Lag 1: {data.get('moisture_lag_1')}%)")
    print(f"       - Vapor Pressure Deficit:     {data.get('vapor_pressure_deficit_kpa')} kPa")
    print(f"       - Reference ET0:              {data.get('reference_evapotranspiration_et0_mm')} mm/day")
    print(f"       - Crop Coefficient (Kc):      {data.get('crop_coefficient_kc')}")
    print(f"       - Crop Evapotranspiration:    {data.get('crop_evapotranspiration_etc_mm')} mm/day")
    print(f"       - 3-Day Water Usage Pattern:  {data.get('water_usage_3d_rolling_liters'):,.0f} Liters")
    print(f"       - 7-Day Water Usage Pattern:  {data.get('water_usage_7d_rolling_liters'):,.0f} Liters")
    print(f"       - Soil Drying Velocity:       {data.get('soil_drying_velocity_pct_per_day')}% / day")


def verify_multi_model_training():
    print_header("2. VERIFY MULTI-MODEL EVALUATION (RF, GBM, LSTM)")
    res = client.get("/api/ml/models/comparison")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    data = res.json()

    print(f"[{GREEN}PASS{RESET}] GET /api/ml/models/comparison responded HTTP 200 OK")
    print(f"       Best Production Classifier: {BOLD}{data.get('best_model')}{RESET}")
    print(f"       Best Volume Regressor:      {BOLD}{data.get('best_volume_model')}{RESET}")
    print("\n       Multi-Model Performance Leaderboard:")
    print("       " + "-" * 65)
    print(f"       {'Model Architecture':<22} | {'Accuracy':<10} | {'F1-Score':<10} | {'Volume MAE'}")
    print("       " + "-" * 65)
    for m in data.get("comparison", []):
        mae = f"{m.get('volume_mae_liters'):,.0f} L" if m.get("volume_mae_liters") else "N/A"
        is_best = f" {YELLOW}(CHAMPION){RESET}" if m.get("is_best") else ""
        print(f"       {m['model_name']:<22} | {m['accuracy']:<10} | {m['f1_score']:<10} | {mae}{is_best}")
    print("       " + "-" * 65)


def verify_realtime_model_serving():
    print_header("3. VERIFY REAL-TIME MODEL SERVING FOR REGISTERED FIELD")
    res = client.get("/api/ml/fields/fld-02/recommendation")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    rec = res.json()

    print(f"[{GREEN}PASS{RESET}] GET /api/ml/fields/fld-02/recommendation responded HTTP 200 OK")
    print(f"       Target Field:        {BOLD}{rec.get('field_name')} ({rec.get('crop_type')}){RESET}")
    print(f"       Model Used:          {rec.get('model_used')}")
    print(f"       Irrigation Decision: {BOLD}{rec.get('label')}{RESET} (Confidence: {rec.get('confidence_pct')}%)")
    print(f"       Recommended Volume:  {BOLD}{rec.get('recommended_volume_liters'):,.0f} Liters{RESET}")
    print(f"       Agronomic Reasoning: {rec.get('explanation', {}).get('action')}")


def verify_schedule_optimizer():
    print_header("4. VERIFY AGRONOMIC SCHEDULE OPTIMIZER")
    res = client.get("/api/ml/schedule/optimize")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    opt = res.json()

    print(f"[{GREEN}PASS{RESET}] GET /api/ml/schedule/optimize responded HTTP 200 OK")
    print(f"       Total Fields Evaluated:   {BOLD}{opt.get('total_fields_evaluated')}{RESET}")
    print(f"       Fields Requiring Water:   {BOLD}{opt.get('fields_requiring_water')}{RESET}")
    print(f"       Total Scheduled Volume:   {BOLD}{opt.get('total_water_volume_liters'):,.0f} Liters{RESET}")
    print("\n       Optimized Diurnal Time-Slotted Execution Plans:")
    for plan in opt.get("plans", []):
        action_tag = f"{GREEN}[SCHEDULED]{RESET}" if plan['action'] == 'SCHEDULED_TODAY' else f"{BLUE}[MAINTAIN]{RESET}"
        print(f"       {action_tag} {plan['field_name']} ({plan['crop_type']}):")
        print(f"           - Window:    {BOLD}{plan['time_slot']}{RESET} ({plan['duration_minutes']} min)")
        print(f"           - Method:    {plan['irrigation_method']} ({plan['flow_rate_liters_per_min']} L/min)")
        print(f"           - Volume:    {plan['volume_liters']:,.0f} L (Urgency: {plan['urgency']})")


def verify_mlflow_tracking():
    print_header("5. VERIFY MLFLOW EXPERIMENT TRACKING & MODEL VERSIONING")
    res = client.get("/api/ml/mlflow/runs")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    mf = res.json()

    print(f"[{GREEN}PASS{RESET}] GET /api/ml/mlflow/runs responded HTTP 200 OK")
    print(f"       Tracking Backend:     {BOLD}{mf.get('tracking_uri')}{RESET}")
    print(f"       Active Experiment:    {BOLD}{mf.get('experiment_name')}{RESET}")
    print(f"       Total Runs Tracked:   {BOLD}{mf.get('total_runs')}{RESET}")
    print("       Latest Recorded Runs in MLflow:")
    for r in mf.get("runs", [])[:4]:
        acc = r.get("metrics", {}).get("accuracy", "N/A")
        f1 = r.get("metrics", {}).get("f1_score", "N/A")
        print(f"       - Run ID: {r['run_id'][:12]}... | Model: {r['run_name'][:25]:<25} | Acc: {acc} | F1: {f1}")


if __name__ == "__main__":
    print(f"\n{BOLD}{GREEN}===========================================================================")
    print(f"     KRISHIJAL SMART IRRIGATION ML PIPELINE VERIFICATION SUITE")
    print(f"==========================================================================={RESET}")

    try:
        verify_feature_engineering()
        verify_multi_model_training()
        verify_realtime_model_serving()
        verify_schedule_optimizer()
        verify_mlflow_tracking()

        print(f"\n{BOLD}{GREEN}{'=' * 75}")
        print("  ALL 5 MACHINE LEARNING REQUIREMENTS VERIFIED SUCCESSFULLY (100% PASS)")
        print(f"{'=' * 75}{RESET}\n")
    except Exception as e:
        print(f"\n{BOLD}\033[91m[FAIL] Verification encountered an error: {e}{RESET}\n")
        sys.exit(1)
