"""MLflow Experiment Tracking and Model Versioning for KrishiJal.

Manages:
1. Dedicated MLflow experiments stored persistently in SQLite + local artifact store:
   - KrishiJal_Irrigation_Classification
   - KrishiJal_Irrigation_Volume
   - KrishiJal_Irrigation_LSTM
2. Run logging: hyperparameters, dataset fingerprint, split sizes, feature list,
   classification/regression metrics, and serialized model/preprocessor artifacts.
3. MLflow Model Registry with explicit lifecycle stages/aliases:
   - Candidate, Production, Archived
   - Guards against auto-replacing a better Production model with a worse one.
4. Full run/experiment/version query, comparison, promotion, and archiving APIs.
"""
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
_ENV_DATA_DIR = os.getenv("ML_DATA_DIR", "").strip()
DATA_DIR = Path(_ENV_DATA_DIR) if _ENV_DATA_DIR else (BASE_DIR / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

SQLITE_DB_PATH = DATA_DIR / "mlflow.db"
TRACKING_URI = f"sqlite:///{SQLITE_DB_PATH.as_posix()}"
os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"

EXPERIMENT_CLASSIFICATION = "KrishiJal_Irrigation_Classification"
EXPERIMENT_VOLUME = "KrishiJal_Irrigation_Volume"
EXPERIMENT_LSTM = "KrishiJal_Irrigation_LSTM"
EXPERIMENT_NAME = EXPERIMENT_CLASSIFICATION  # Default primary experiment alias
ALL_EXPERIMENTS = [EXPERIMENT_CLASSIFICATION, EXPERIMENT_VOLUME, EXPERIMENT_LSTM]

REGISTERED_CLASSIFIER_NAME = "KrishiJal_Irrigation_Classifier"
REGISTERED_VOLUME_NAME = "KrishiJal_Irrigation_Volume_Regressor"
REGISTERED_LSTM_NAME = "KrishiJal_Irrigation_LSTM_Model"
REGISTERED_MODEL_NAME = REGISTERED_CLASSIFIER_NAME

ARTIFACTS_DIR = DATA_DIR / "mlflow_artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
LOCAL_RUNS_FILE = DATA_DIR / "local_mlflow_runs.json"
PRODUCTION_REGISTRY_FILE = DATA_DIR / "production_model_registry.json"

try:
    import mlflow
    from mlflow.tracking import MlflowClient
    MLFLOW_AVAILABLE = True
except ImportError:
    mlflow = None
    MlflowClient = None
    MLFLOW_AVAILABLE = False
    logger.warning("MLflow library not installed; local fallback active.")


def _get_client() -> Optional["MlflowClient"]:
    if not MLFLOW_AVAILABLE:
        return None
    mlflow.set_tracking_uri(TRACKING_URI)
    return MlflowClient(tracking_uri=TRACKING_URI)


def init_mlflow() -> Dict[str, str]:
    """Initializes the MLflow tracking URI and ensures all 3 KrishiJal experiments exist."""
    if not MLFLOW_AVAILABLE:
        return {}
    exp_ids: Dict[str, str] = {}
    try:
        os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
        mlflow.set_tracking_uri(TRACKING_URI)
        client = MlflowClient(tracking_uri=TRACKING_URI)
        for exp_name in ALL_EXPERIMENTS:
            exp = client.get_experiment_by_name(exp_name)
            if not exp:
                exp_id = client.create_experiment(
                    name=exp_name,
                    artifact_location=f"file:///{(ARTIFACTS_DIR / exp_name).as_posix()}",
                    tags={"project": "KrishiJal", "domain": "Smart Irrigation"},
                )
            else:
                if exp.lifecycle_stage == "deleted":
                    client.restore_experiment(exp.experiment_id)
                exp_id = exp.experiment_id
            exp_ids[exp_name] = str(exp_id)
        mlflow.set_experiment(EXPERIMENT_CLASSIFICATION)
    except Exception as e:
        logger.warning("MLflow initialization warning: %s", e)
    return exp_ids


def log_model_run(
    model_name: str,
    params: Dict[str, Any],
    metrics: Dict[str, float],
    experiment_name: str = EXPERIMENT_CLASSIFICATION,
    tags: Optional[Dict[str, str]] = None,
    artifacts: Optional[Dict[str, str]] = None,
) -> str:
    """Logs a training run with parameters, numeric metrics, tags, and file artifacts to MLflow."""
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    run_tags = {
        "model_architecture": model_name,
        "experiment_name": experiment_name,
        "framework": "PyTorch" if "LSTM" in model_name else "scikit-learn",
    }
    if tags:
        run_tags.update(tags)

    if MLFLOW_AVAILABLE:
        try:
            init_mlflow()
            mlflow.set_experiment(experiment_name)
            run_label = f"{model_name}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
            with mlflow.start_run(run_name=run_label) as run:
                for k, v in params.items():
                    val_str = str(v)
                    if len(val_str) > 490:
                        val_str = val_str[:487] + "..."
                    mlflow.log_param(k, val_str)
                for k, v in metrics.items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        mlflow.log_metric(k, float(v))
                mlflow.set_tags(run_tags)
                if artifacts:
                    for art_subpath, art_path in artifacts.items():
                        if art_path and os.path.exists(art_path):
                            mlflow.log_artifact(art_path, artifact_path=art_subpath)
                run_id = run.info.run_id
                logger.info("MLflow logged run %s in experiment %s (%s)", run_id, experiment_name, model_name)
                return run_id
        except Exception as e:
            logger.warning("MLflow log_model_run failed (%s); saving locally.", e)

    local_record = {
        "run_id": run_id,
        "run_name": f"{model_name}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
        "experiment_name": experiment_name,
        "status": "FINISHED",
        "start_time": datetime.now(timezone.utc).isoformat(),
        "parameters": params,
        "metrics": {k: float(v) for k, v in metrics.items() if isinstance(v, (int, float))},
        "tags": run_tags,
    }
    runs = []
    if LOCAL_RUNS_FILE.exists():
        try:
            runs = json.loads(LOCAL_RUNS_FILE.read_text(encoding="utf-8"))
        except Exception:
            runs = []
    runs.insert(0, local_record)
    LOCAL_RUNS_FILE.write_text(json.dumps(runs[:100], indent=2), encoding="utf-8")
    return run_id


def _ensure_registered_model(client: "MlflowClient", registered_name: str, description: str) -> None:
    try:
        client.get_registered_model(registered_name)
    except Exception:
        try:
            client.create_registered_model(name=registered_name, description=description)
        except Exception as e:
            logger.debug("create_registered_model note for %s: %s", registered_name, e)


def _get_primary_metric(registered_name: str, metrics: Dict[str, Any]) -> Tuple[str, float, bool]:
    """Returns (metric_key, score, higher_is_better)."""
    if registered_name == REGISTERED_VOLUME_NAME:
        if "volume_r2" in metrics and metrics["volume_r2"] is not None:
            return "volume_r2", float(metrics["volume_r2"]), True
        return "volume_mae_liters", float(metrics.get("volume_mae_liters", 1e9)), False
    # Classifier or LSTM
    f1 = float(metrics.get("f1_score", 0.0))
    roc = float(metrics.get("roc_auc", f1))
    return "f1_score", round((f1 * 0.7) + (roc * 0.3), 4), True


def register_model_version(
    run_id: str,
    registered_name: str,
    architecture: str,
    metrics: Dict[str, float],
    artifact_subpath: str = "model",
    auto_promote_if_better: bool = True,
    description: str = "",
) -> Dict[str, Any]:
    """Registers a new model version in MLflow Model Registry as Candidate,
    and promotes it to Production ONLY if no Production version exists or if it beats
    (or matches without regressing) the current Production metric.
    """
    version_num = "1"
    lifecycle_stage = "Candidate"
    promotion_reason = "Registered as Candidate version."

    if MLFLOW_AVAILABLE:
        try:
            init_mlflow()
            client = _get_client()
            if client:
                _ensure_registered_model(
                    client,
                    registered_name,
                    description or f"KrishiJal registered model: {registered_name}",
                )
                # Verify artifact source exists for run
                run = client.get_run(run_id)
                artifact_uri = run.info.artifact_uri
                source_uri = f"{artifact_uri}/{artifact_subpath}"

                mv = client.create_model_version(
                    name=registered_name,
                    source=source_uri,
                    run_id=run_id,
                    description=f"{architecture} trained on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
                    tags={
                        "architecture": architecture,
                        "lifecycle_stage": "Candidate",
                        "metrics_json": json.dumps(metrics),
                    },
                )
                version_num = str(mv.version)
                client.set_registered_model_alias(registered_name, "candidate", version_num)

                # Evaluate against current Production version
                current_prod = None
                try:
                    current_prod = client.get_model_version_by_alias(registered_name, "production")
                except Exception:
                    current_prod = None

                metric_key, new_score, higher_better = _get_primary_metric(registered_name, metrics)
                should_promote = False

                if current_prod is None:
                    should_promote = True
                    promotion_reason = "Initial Production baseline promoted automatically."
                elif auto_promote_if_better:
                    prod_metrics_raw = (current_prod.tags or {}).get("metrics_json")
                    prod_metrics = json.loads(prod_metrics_raw) if prod_metrics_raw else {}
                    _, prod_score, _ = _get_primary_metric(registered_name, prod_metrics)
                    if (higher_better and new_score >= prod_score) or (not higher_better and new_score <= prod_score):
                        should_promote = True
                        promotion_reason = (
                            f"Promoted to Production ({metric_key}: {new_score:.4f} >= prior {prod_score:.4f})."
                        )
                    else:
                        promotion_reason = (
                            f"Kept as Candidate ({metric_key}: {new_score:.4f} did not beat Production {prod_score:.4f})."
                        )

                if should_promote:
                    if current_prod is not None and str(current_prod.version) != version_num:
                        client.set_model_version_tag(registered_name, str(current_prod.version), "lifecycle_stage", "Archived")
                        client.set_registered_model_alias(registered_name, "archived", str(current_prod.version))
                    client.set_registered_model_alias(registered_name, "production", version_num)
                    client.set_model_version_tag(registered_name, version_num, "lifecycle_stage", "Production")
                    lifecycle_stage = "Production"
                else:
                    client.set_model_version_tag(registered_name, version_num, "lifecycle_stage", "Candidate")
        except Exception as e:
            logger.warning("MLflow Model Registry version creation failed for %s: %s", registered_name, e)

    return {
        "registered_model_name": registered_name,
        "selected_architecture": architecture,
        "source_run_id": run_id,
        "version": version_num,
        "lifecycle_stage": lifecycle_stage,
        "promotion_reason": promotion_reason,
        "registered_at": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "status": "Production-Ready" if lifecycle_stage == "Production" else lifecycle_stage,
        "mlflow_tracking_uri": TRACKING_URI,
    }


def register_production_model_version(
    run_id: str,
    model_name: str,
    metrics: Dict[str, float],
    version_tag: str = "1.2.0",
) -> Dict[str, Any]:
    """Registers the champion classifier in MLflow Model Registry and persists registry snapshot."""
    info = register_model_version(
        run_id=run_id,
        registered_name=REGISTERED_CLASSIFIER_NAME,
        architecture=model_name,
        metrics=metrics,
        artifact_subpath="classifier",
        auto_promote_if_better=True,
    )
    info["semantic_version"] = version_tag
    PRODUCTION_REGISTRY_FILE.write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def promote_model_version(registered_name: str, version: str, force: bool = False) -> Dict[str, Any]:
    """Explicitly promotes a Candidate/Archived model version to Production in MLflow Registry."""
    client = _get_client()
    if not client:
        raise RuntimeError("MLflow tracking client is unavailable.")

    target_mv = client.get_model_version(registered_name, str(version))
    target_metrics = json.loads((target_mv.tags or {}).get("metrics_json", "{}") or "{}")

    current_prod = None
    try:
        current_prod = client.get_model_version_by_alias(registered_name, "production")
    except Exception:
        current_prod = None

    if current_prod and str(current_prod.version) == str(version):
        return {
            "status": "already_production",
            "registered_model_name": registered_name,
            "version": str(version),
            "message": f"Version v{version} is already the active Production model.",
        }

    if current_prod and not force:
        prod_metrics = json.loads((current_prod.tags or {}).get("metrics_json", "{}") or "{}")
        m_key, new_score, higher_better = _get_primary_metric(registered_name, target_metrics)
        _, prod_score, _ = _get_primary_metric(registered_name, prod_metrics)
        if prod_metrics and ((higher_better and new_score < prod_score) or (not higher_better and new_score > prod_score)):
            raise ValueError(
                f"Guard blocked promotion: v{version} ({m_key}={new_score:.4f}) performs worse than current Production v{current_prod.version} ({m_key}={prod_score:.4f})."
            )

    if current_prod:
        client.set_model_version_tag(registered_name, str(current_prod.version), "lifecycle_stage", "Archived")
        client.set_registered_model_alias(registered_name, "archived", str(current_prod.version))

    client.set_registered_model_alias(registered_name, "production", str(version))
    client.set_model_version_tag(registered_name, str(version), "lifecycle_stage", "Production")

    # Sync production registry JSON if classifier
    if registered_name == REGISTERED_CLASSIFIER_NAME:
        arch = (target_mv.tags or {}).get("architecture", "RandomForest")
        snapshot = {
            "registered_model_name": registered_name,
            "selected_architecture": arch,
            "source_run_id": target_mv.run_id,
            "version": str(version),
            "lifecycle_stage": "Production",
            "registered_at": datetime.now(timezone.utc).isoformat(),
            "metrics": target_metrics,
            "status": "Production-Ready",
            "mlflow_tracking_uri": TRACKING_URI,
        }
        PRODUCTION_REGISTRY_FILE.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

    return {
        "status": "promoted",
        "registered_model_name": registered_name,
        "version": str(version),
        "previous_production_version": str(current_prod.version) if current_prod else None,
        "message": f"Model {registered_name} v{version} promoted to Production.",
    }


def archive_model_version(registered_name: str, version: str) -> Dict[str, Any]:
    """Archives a model version in MLflow Model Registry (protects active Production version)."""
    client = _get_client()
    if not client:
        raise RuntimeError("MLflow tracking client is unavailable.")

    try:
        current_prod = client.get_model_version_by_alias(registered_name, "production")
        if current_prod and str(current_prod.version) == str(version):
            raise ValueError(
                f"Cannot archive active Production model v{version}. Promote another version to Production first."
            )
    except ValueError:
        raise
    except Exception:
        pass

    client.get_model_version(registered_name, str(version))
    client.set_model_version_tag(registered_name, str(version), "lifecycle_stage", "Archived")
    client.set_registered_model_alias(registered_name, "archived", str(version))
    return {
        "status": "archived",
        "registered_model_name": registered_name,
        "version": str(version),
        "message": f"Model {registered_name} v{version} moved to Archived stage.",
    }


def list_experiments() -> List[Dict[str, Any]]:
    """Lists all active MLflow experiments with run counts."""
    client = _get_client()
    if not client:
        return []
    init_mlflow()
    experiments = []
    for exp_name in ALL_EXPERIMENTS:
        exp = client.get_experiment_by_name(exp_name)
        if exp:
            runs = client.search_runs(experiment_ids=[exp.experiment_id], max_results=200)
            experiments.append({
                "experiment_id": exp.experiment_id,
                "name": exp.name,
                "artifact_location": exp.artifact_location,
                "lifecycle_stage": exp.lifecycle_stage,
                "run_count": len(runs),
            })
    return experiments


def get_all_experiment_runs(
    limit: int = 30,
    experiment_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieves recorded training runs across all or a specific MLflow experiment."""
    client = _get_client()
    if client:
        try:
            init_mlflow()
            exp_ids: List[str] = []
            exp_name_by_id: Dict[str, str] = {}
            target_names = [experiment_name] if experiment_name else ALL_EXPERIMENTS
            for name in target_names:
                exp = client.get_experiment_by_name(name)
                if exp:
                    exp_ids.append(exp.experiment_id)
                    exp_name_by_id[exp.experiment_id] = exp.name

            if exp_ids:
                runs = client.search_runs(
                    experiment_ids=exp_ids,
                    max_results=limit,
                    order_by=["start_time DESC"],
                )
                results = []
                for r in runs:
                    artifacts_list = []
                    try:
                        artifacts_list = [a.path for a in client.list_artifacts(r.info.run_id)]
                    except Exception:
                        pass
                    results.append({
                        "run_id": r.info.run_id,
                        "run_name": r.info.run_name,
                        "experiment_id": r.info.experiment_id,
                        "experiment_name": exp_name_by_id.get(r.info.experiment_id, EXPERIMENT_CLASSIFICATION),
                        "status": r.info.status,
                        "start_time": datetime.fromtimestamp(r.info.start_time / 1000.0, timezone.utc).isoformat() if r.info.start_time else None,
                        "end_time": datetime.fromtimestamp(r.info.end_time / 1000.0, timezone.utc).isoformat() if r.info.end_time else None,
                        "parameters": dict(r.data.params),
                        "metrics": {k: round(float(v), 4) for k, v in r.data.metrics.items()},
                        "tags": {k: v for k, v in r.data.tags.items() if not k.startswith("mlflow.")},
                        "artifacts": artifacts_list,
                    })
                return results
        except Exception as e:
            logger.warning("Could not read runs from MLflow: %s", e)

    if LOCAL_RUNS_FILE.exists():
        try:
            return json.loads(LOCAL_RUNS_FILE.read_text(encoding="utf-8"))[:limit]
        except Exception:
            pass
    return []


def get_run_details(run_id: str) -> Dict[str, Any]:
    """Retrieves full parameters, metrics, tags, and artifacts for a single MLflow run."""
    client = _get_client()
    if not client:
        raise RuntimeError("MLflow tracking client is unavailable.")
    r = client.get_run(run_id)
    exp = client.get_experiment(r.info.experiment_id)
    artifacts = []
    try:
        artifacts = [
            {"path": a.path, "is_dir": a.is_dir, "file_size": a.file_size}
            for a in client.list_artifacts(run_id)
        ]
    except Exception:
        pass
    return {
        "run_id": r.info.run_id,
        "run_name": r.info.run_name,
        "experiment_id": r.info.experiment_id,
        "experiment_name": exp.name if exp else None,
        "status": r.info.status,
        "start_time": datetime.fromtimestamp(r.info.start_time / 1000.0, timezone.utc).isoformat() if r.info.start_time else None,
        "end_time": datetime.fromtimestamp(r.info.end_time / 1000.0, timezone.utc).isoformat() if r.info.end_time else None,
        "artifact_uri": r.info.artifact_uri,
        "parameters": dict(r.data.params),
        "metrics": {k: round(float(v), 4) for k, v in r.data.metrics.items()},
        "tags": {k: v for k, v in r.data.tags.items() if not k.startswith("mlflow.")},
        "artifacts": artifacts,
    }


def list_registered_model_versions() -> List[Dict[str, Any]]:
    """Lists all registered models and their Candidate/Production/Archived versions."""
    client = _get_client()
    if not client:
        return []
    init_mlflow()
    models_out: List[Dict[str, Any]] = []
    try:
        reg_models = client.search_registered_models()
        for rm in reg_models:
            aliases_by_ver: Dict[str, List[str]] = {}
            for alias_name, ver in (rm.aliases or {}).items():
                aliases_by_ver.setdefault(str(ver), []).append(alias_name)

            versions = client.search_model_versions(f"name='{rm.name}'")
            version_rows = []
            for mv in sorted(versions, key=lambda x: int(x.version), reverse=True):
                tags = dict(mv.tags or {})
                ver_aliases = aliases_by_ver.get(str(mv.version), [])
                stage = tags.get("lifecycle_stage")
                if "production" in ver_aliases:
                    stage = "Production"
                elif not stage:
                    stage = "Candidate"
                metrics_dict = {}
                if "metrics_json" in tags:
                    try:
                        metrics_dict = json.loads(tags["metrics_json"])
                    except Exception:
                        pass
                version_rows.append({
                    "name": rm.name,
                    "version": str(mv.version),
                    "run_id": mv.run_id,
                    "architecture": tags.get("architecture", rm.name),
                    "lifecycle_stage": stage,
                    "aliases": ver_aliases,
                    "metrics": metrics_dict,
                    "status": mv.status,
                    "creation_timestamp": datetime.fromtimestamp(mv.creation_timestamp / 1000.0, timezone.utc).isoformat() if mv.creation_timestamp else None,
                    "description": mv.description,
                })
            models_out.append({
                "name": rm.name,
                "description": rm.description,
                "aliases": dict(rm.aliases or {}),
                "versions": version_rows,
            })
    except Exception as e:
        logger.warning("list_registered_model_versions failed: %s", e)
    return models_out


def get_current_production_models() -> Dict[str, Any]:
    """Returns the currently promoted Production versions across registered models."""
    client = _get_client()
    prod_map: Dict[str, Any] = {}
    if client:
        for reg_name in [REGISTERED_CLASSIFIER_NAME, REGISTERED_VOLUME_NAME, REGISTERED_LSTM_NAME]:
            try:
                mv = client.get_model_version_by_alias(reg_name, "production")
                tags = dict(mv.tags or {})
                prod_map[reg_name] = {
                    "name": reg_name,
                    "version": str(mv.version),
                    "run_id": mv.run_id,
                    "architecture": tags.get("architecture", reg_name),
                    "lifecycle_stage": "Production",
                    "metrics": json.loads(tags.get("metrics_json", "{}") or "{}"),
                    "creation_timestamp": datetime.fromtimestamp(mv.creation_timestamp / 1000.0, timezone.utc).isoformat() if mv.creation_timestamp else None,
                }
            except Exception:
                continue

    registry_file_data = None
    if PRODUCTION_REGISTRY_FILE.exists():
        try:
            registry_file_data = json.loads(PRODUCTION_REGISTRY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "tracking_uri": TRACKING_URI,
        "experiments": ALL_EXPERIMENTS,
        "production_models": prod_map,
        "active_registry_snapshot": registry_file_data,
    }
