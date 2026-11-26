"""MLflow Experiment Tracking and Model Versioning for KrishiJal.

Manages:
1. Experiment setup ("KrishiJal-Smart-Irrigation")
2. Logging parameters, metrics (Accuracy, F1, ROC-AUC, MAE, R2), and artifacts
3. MLflow Model Registry for versioned promotion (v1.0.0, v1.1.0, etc.)
4. Graceful fallback: Built-in local JSON tracking store when MLflow is not present.
"""
import os
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
import uuid

logger = logging.getLogger(__name__)

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SQLITE_DB_PATH = DATA_DIR / "mlflow.db"
TRACKING_URI = f"sqlite:///{SQLITE_DB_PATH.as_posix()}"
os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
EXPERIMENT_NAME = "KrishiJal-Smart-Irrigation"
REGISTERED_MODEL_NAME = "KrishiJal_Production_Irrigation_Model"

ARTIFACTS_DIR = DATA_DIR / "mlflow_artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
LOCAL_RUNS_FILE = DATA_DIR / "local_mlflow_runs.json"

# Safe optional import of MLflow
try:
    import mlflow
    from mlflow.tracking import MlflowClient
    MLFLOW_AVAILABLE = True
except ImportError:
    mlflow = None
    MlflowClient = None
    MLFLOW_AVAILABLE = False
    logger.info("MLflow library not installed in current environment; using built-in local JSON tracking store.")


def init_mlflow():
    """Initializes MLflow tracking URI and default experiment if available."""
    if not MLFLOW_AVAILABLE:
        return None
    try:
        os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
        mlflow.set_tracking_uri(TRACKING_URI)
        experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
        if not experiment:
            experiment_id = mlflow.create_experiment(
                name=EXPERIMENT_NAME,
                artifact_location=f"file:///{ARTIFACTS_DIR.as_posix()}",
                tags={"project": "KrishiJal", "organization": "Infosys Springboard 7.0"},
            )
        else:
            experiment_id = experiment.experiment_id
        mlflow.set_experiment(EXPERIMENT_NAME)
        return experiment_id
    except Exception as e:
        logger.warning(f"MLflow experiment init warning: {e}")
        return None


def _save_local_run(run_data: Dict[str, Any]):
    """Appends run data to local JSON store as a resilient fallback."""
    runs = []
    if LOCAL_RUNS_FILE.exists():
        try:
            with open(LOCAL_RUNS_FILE, "r", encoding="utf-8") as f:
                runs = json.load(f)
        except Exception:
            runs = []
    runs.insert(0, run_data)
    try:
        with open(LOCAL_RUNS_FILE, "w", encoding="utf-8") as f:
            json.dump(runs[:50], f, indent=2)
    except Exception as e:
        logger.warning(f"Could not persist local run: {e}")


def log_model_run(
    model_name: str,
    params: Dict[str, Any],
    metrics: Dict[str, float],
    tags: Optional[Dict[str, str]] = None,
    artifacts: Optional[Dict[str, str]] = None,
) -> str:
    """Logs a single model training and evaluation run to MLflow or local fallback."""
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    run_tags = {"model_architecture": model_name, "framework": "scikit-learn / PyTorch"}
    if tags:
        run_tags.update(tags)

    if MLFLOW_AVAILABLE:
        try:
            init_mlflow()
            with mlflow.start_run(run_name=f"{model_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}") as run:
                for k, v in params.items():
                    mlflow.log_param(k, v)
                for k, v in metrics.items():
                    if isinstance(v, (int, float)):
                        mlflow.log_metric(k, float(v))
                mlflow.set_tags(run_tags)
                if artifacts:
                    for art_name, art_path in artifacts.items():
                        if os.path.exists(art_path):
                            mlflow.log_artifact(art_path)
                run_id = run.info.run_id
                logger.info(f"MLflow logged run {run_id} for model {model_name}")
                return run_id
        except Exception as e:
            logger.warning(f"MLflow start_run failed, falling back to local tracking: {e}")

    # Fallback to local store
    local_record = {
        "run_id": run_id,
        "run_name": f"{model_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "status": "FINISHED",
        "start_time": datetime.now(timezone.utc).isoformat(),
        "parameters": params,
        "metrics": metrics,
        "tags": run_tags,
    }
    _save_local_run(local_record)
    return run_id


def get_all_experiment_runs(limit: int = 20) -> List[Dict[str, Any]]:
    """Retrieves recorded training runs from MLflow or the local fallback store."""
    if MLFLOW_AVAILABLE:
        try:
            init_mlflow()
            client = MlflowClient()
            experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
            if experiment:
                runs = client.search_runs(
                    experiment_ids=[experiment.experiment_id],
                    max_results=limit,
                    order_by=["start_time DESC"],
                )
                results = []
                for r in runs:
                    results.append({
                        "run_id": r.info.run_id,
                        "run_name": r.info.run_name,
                        "status": r.info.status,
                        "start_time": datetime.fromtimestamp(r.info.start_time / 1000.0, timezone.utc).isoformat() if r.info.start_time else None,
                        "parameters": r.data.params,
                        "metrics": r.data.metrics,
                        "tags": r.data.tags,
                    })
                if results:
                    return results
        except Exception as e:
            logger.warning(f"Could not read from MLflow client, falling back to local runs: {e}")

    # Local fallback
    if LOCAL_RUNS_FILE.exists():
        try:
            with open(LOCAL_RUNS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)[:limit]
        except Exception:
            pass
    return []


def register_production_model_version(
    run_id: str,
    model_name: str,
    metrics: Dict[str, float],
    version_tag: str = "1.0.0",
) -> Dict[str, Any]:
    """Registers and versions a trained model artifact in the model repository."""
    model_meta = {
        "registered_model_name": REGISTERED_MODEL_NAME,
        "selected_architecture": model_name,
        "source_run_id": run_id,
        "version": version_tag,
        "registered_at": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "status": "Production-Ready",
        "mlflow_tracking_uri": TRACKING_URI,
    }

    meta_file = DATA_DIR / "production_model_registry.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(model_meta, f, indent=2)

    return model_meta
