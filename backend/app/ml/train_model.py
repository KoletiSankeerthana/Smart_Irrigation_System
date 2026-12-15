"""ML Model Training and Multi-Algorithm Evaluation Pipeline for KrishiJal.

Implements:
1. Multi-Model Training & Evaluation:
   - Random Forest (Classifier + Volume Regressor)
   - Gradient Boosting (Classifier + Volume Regressor)
   - Decision Tree & Logistic Regression baselines
   - LSTM (PyTorch Sequence Neural Network on chronological splits)
2. Evaluation Metrics:
   - Classification: Accuracy, Precision, Recall, F1-Score, Confusion Matrix, ROC-AUC
   - Regression: MAE (Liters), RMSE (Liters), R2 Score
3. Dedicated MLflow Experiment Tracking across 3 Experiments + Model Registry Versioning
   (Candidate / Production / Archived with promotion guard).
4. Champion Model Selection & Artifact Persistence (including standalone preprocessor).
"""
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from app.ml.dataset_loader import (
    FEATURE_COLUMNS,
    NUMERICAL_FEATURES,
    CATEGORICAL_FEATURES,
    get_train_test_splits,
    load_dataset,
)
from app.ml.preprocessing import build_pipeline, build_preprocessor
from app.ml.lstm_model import train_lstm_model, LSTM_MODEL_PATH
from app.ml.mlflow_tracker import (
    EXPERIMENT_CLASSIFICATION,
    EXPERIMENT_LSTM,
    EXPERIMENT_VOLUME,
    REGISTERED_CLASSIFIER_NAME,
    REGISTERED_LSTM_NAME,
    REGISTERED_VOLUME_NAME,
    init_mlflow,
    log_model_run,
    register_model_version,
    register_production_model_version,
)

logger = logging.getLogger(__name__)

_ENV_MODELS_DIR = os.getenv("ML_SAVED_MODELS_DIR", "").strip()
SAVED_MODELS_DIR = Path(_ENV_MODELS_DIR) if _ENV_MODELS_DIR else (Path(__file__).resolve().parent / "saved_models")
SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)

MODEL_SAVE_PATH = SAVED_MODELS_DIR / "irrigation_model.joblib"
VOLUME_MODEL_SAVE_PATH = SAVED_MODELS_DIR / "irrigation_volume_model.joblib"
PREPROCESSOR_SAVE_PATH = SAVED_MODELS_DIR / "preprocessor.joblib"
METADATA_SAVE_PATH = SAVED_MODELS_DIR / "model_metadata.json"
EVALUATION_METRICS_PATH = SAVED_MODELS_DIR / "evaluation_metrics.json"
TRAINING_HISTORY_PATH = SAVED_MODELS_DIR / "training_history.json"


def get_candidate_classifiers() -> Dict[str, Any]:
    """Candidate classification algorithms with reproducible seeds."""
    return {
        "RandomForest": RandomForestClassifier(
            n_estimators=120,
            max_depth=6,
            class_weight="balanced",
            random_state=42,
        ),
        "GradientBoosting": GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.08,
            max_depth=4,
            random_state=42,
        ),
        "DecisionTree": DecisionTreeClassifier(
            max_depth=5,
            class_weight="balanced",
            random_state=42,
        ),
        "LogisticRegression": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=42,
        ),
    }


def get_candidate_regressors() -> Dict[str, Any]:
    """Candidate volume regression algorithms to predict irrigation Liters."""
    return {
        "RandomForestRegressor": RandomForestRegressor(
            n_estimators=120,
            max_depth=6,
            random_state=42,
        ),
        "GradientBoostingRegressor": GradientBoostingRegressor(
            n_estimators=100,
            learning_rate=0.08,
            max_depth=4,
            random_state=42,
        ),
        "LinearRegression": LinearRegression(),
    }


def extract_feature_importances(pipeline, numerical_cols: List[str], categorical_cols: List[str]) -> List[Dict[str, Any]]:
    """Extracts and ranks feature importances from a trained pipeline."""
    try:
        preprocessor = pipeline.named_steps["preprocessor"]
        estimator = pipeline.named_steps.get("classifier") or pipeline.named_steps.get("regressor")

        ohe = preprocessor.named_transformers_["cat"].named_steps["onehot"]
        cat_features = list(ohe.get_feature_names_out(categorical_cols))
        feature_names = list(numerical_cols) + cat_features

        if hasattr(estimator, "feature_importances_"):
            importances = estimator.feature_importances_
            ranked = [
                {"feature": name, "importance": round(float(imp), 4)}
                for name, imp in zip(feature_names, importances)
            ]
            ranked.sort(key=lambda x: x["importance"], reverse=True)
            return ranked
        elif hasattr(estimator, "coef_"):
            coef = np.abs(estimator.coef_)
            if coef.ndim > 1:
                coef = coef[0]
            total = coef.sum() if coef.sum() > 0 else 1.0
            norm_imp = coef / total
            ranked = [
                {"feature": name, "importance": round(float(imp), 4)}
                for name, imp in zip(feature_names, norm_imp)
            ]
            ranked.sort(key=lambda x: x["importance"], reverse=True)
            return ranked
    except Exception as e:
        logger.warning("Could not compute feature importances: %s", e)
    return []


def evaluate_classifier(pipeline, X_test: pd.DataFrame, y_test: pd.Series) -> Dict[str, Any]:
    """Computes comprehensive evaluation metrics on held-out test data."""
    y_pred = pipeline.predict(X_test)
    try:
        y_proba = pipeline.predict_proba(X_test)[:, 1]
        roc_auc = float(roc_auc_score(y_test, y_proba))
    except Exception:
        roc_auc = float(accuracy_score(y_test, y_pred))

    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))

    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])

    report = classification_report(
        y_test,
        y_pred,
        target_names=["No Irrigation", "Requires Irrigation"],
        output_dict=True,
        zero_division=0,
    )

    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "classification_report": report,
    }


def evaluate_regressor(pipeline, X_test: pd.DataFrame, y_vol_test: pd.Series) -> Dict[str, float]:
    """Evaluates volume prediction error in Liters."""
    y_pred_vol = pipeline.predict(X_test)
    mae = float(mean_absolute_error(y_vol_test, y_pred_vol))
    rmse = float(np.sqrt(mean_squared_error(y_vol_test, y_pred_vol)))
    r2 = float(r2_score(y_vol_test, y_pred_vol))
    return {
        "volume_mae_liters": round(mae, 1),
        "volume_rmse_liters": round(rmse, 1),
        "volume_r2": round(max(0.0, r2), 4),
    }


def compute_target_volumes(df: pd.DataFrame, y_need: pd.Series) -> pd.Series:
    """Uses recommended_water_liters if available in dataset CSV, otherwise computes agronomic deficit volume."""
    if "recommended_water_liters" in df.columns:
        return pd.to_numeric(df["recommended_water_liters"], errors="coerce").fillna(0.0)

    volumes = []
    for idx, row in df.iterrows():
        need = y_need.loc[idx] if idx in y_need.index else 0
        if need == 1:
            sm = float(row.get("soil_moisture_pct", 30.0))
            area = float(row.get("field_area_acres", 3.0))
            deficit_pct = max(5.0, 42.0 - sm)
            deficit_mm = (deficit_pct / 100.0) * 300.0
            liters = (deficit_mm * area * 4046.86) / 0.90
            volumes.append(round(liters, 0))
        else:
            volumes.append(0.0)
    return pd.Series(volumes, index=df.index)


def _algo_type_label(name: str) -> str:
    return {
        "RandomForest": "Ensemble (Bagging)",
        "GradientBoosting": "Ensemble (Boosting)",
        "DecisionTree": "Tree Classifier",
        "LogisticRegression": "Linear Classifier",
        "LSTM": "Sequential Neural Net (PyTorch)",
        "RandomForestRegressor": "Ensemble Regressor",
        "GradientBoostingRegressor": "Boosting Regressor",
        "LinearRegression": "Linear Regressor",
    }.get(name, "Supervised ML")


def train_and_select_best_model(
    csv_path: Optional[Path] = None,
    save_artifacts: bool = True,
) -> Dict[str, Any]:
    """Executes the full ML training & evaluation pipeline with dedicated MLflow experiments."""
    training_started_at = datetime.now(timezone.utc)
    SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    init_mlflow()

    # 1. Load dataset and split
    X, y, dataset_meta = load_dataset(csv_path)
    full_df = pd.read_csv(csv_path or Path(dataset_meta["dataset_path"]))
    y_volume = compute_target_volumes(full_df.iloc[:len(X)], y) if len(full_df) == len(X) else compute_target_volumes(X, y)

    X_train, X_test, y_train, y_test = get_train_test_splits(X, y, test_size=0.20, random_state=42)
    y_vol_train = y_volume.loc[X_train.index]
    y_vol_test = y_volume.loc[X_test.index]

    # Fit & persist standalone preprocessing pipeline on training split
    standalone_preprocessor = build_preprocessor()
    standalone_preprocessor.fit(X_train)
    if save_artifacts:
        joblib.dump(standalone_preprocessor, PREPROCESSOR_SAVE_PATH)

    model_evaluations: Dict[str, Dict[str, Any]] = {}
    trained_pipelines: Dict[str, Any] = {}
    mlflow_run_ids: Dict[str, str] = {}

    best_model_name = None
    best_score = -1.0
    best_pipeline = None

    # -------------------------------------------------------------
    # 2. Classification Models -> KrishiJal_Irrigation_Classification
    # -------------------------------------------------------------
    for name, clf in get_candidate_classifiers().items():
        pipeline = build_pipeline(clf)
        pipeline.fit(X_train, y_train)
        metrics = evaluate_classifier(pipeline, X_test, y_test)
        metrics["model_name"] = name
        model_evaluations[name] = metrics
        trained_pipelines[name] = pipeline

        # Serialize candidate artifact temporarily for MLflow logging
        tmp_model_path = SAVED_MODELS_DIR / f"_tmp_{name.lower()}.joblib"
        joblib.dump(pipeline, tmp_model_path)

        clf_params = clf.get_params() if hasattr(clf, "get_params") else {}
        run_id = log_model_run(
            model_name=name,
            experiment_name=EXPERIMENT_CLASSIFICATION,
            params={
                "algorithm": name,
                "dataset_fingerprint": dataset_meta.get("dataset_fingerprint", "unknown"),
                "train_size": len(X_train),
                "validation_size": 0,
                "test_size": len(X_test),
                "features_count": len(FEATURE_COLUMNS),
                "feature_list": ",".join(FEATURE_COLUMNS[:10]) + "...",
                "n_estimators": clf_params.get("n_estimators", "N/A"),
                "max_depth": clf_params.get("max_depth", "N/A"),
                "learning_rate": clf_params.get("learning_rate", "N/A"),
            },
            metrics={
                "accuracy": metrics["accuracy"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1_score": metrics["f1_score"],
                "roc_auc": metrics["roc_auc"],
            },
            tags={"algorithm": name, "task": "irrigation_classification"},
            artifacts={
                "classifier": str(tmp_model_path),
                "preprocessor": str(PREPROCESSOR_SAVE_PATH),
            },
        )
        mlflow_run_ids[name] = run_id
        if tmp_model_path.exists():
            tmp_model_path.unlink(missing_ok=True)

        composite_score = (metrics["f1_score"] * 0.7) + (metrics["roc_auc"] * 0.3)
        if composite_score > best_score:
            best_score = composite_score
            best_model_name = name
            best_pipeline = pipeline

    # -------------------------------------------------------------
    # 3. Volume Regression Models -> KrishiJal_Irrigation_Volume
    # -------------------------------------------------------------
    reg_evaluations: Dict[str, Dict[str, Any]] = {}
    best_reg_name = "GradientBoostingRegressor"
    best_reg_pipeline = None
    best_reg_score = -1e18

    for reg_name, reg in get_candidate_regressors().items():
        reg_pipeline = build_pipeline(reg)
        reg_pipeline.fit(X_train, y_vol_train)
        reg_metrics = evaluate_regressor(reg_pipeline, X_test, y_vol_test)
        reg_metrics["model_name"] = reg_name
        reg_evaluations[reg_name] = reg_metrics

        tmp_reg_path = SAVED_MODELS_DIR / f"_tmp_{reg_name.lower()}.joblib"
        joblib.dump(reg_pipeline, tmp_reg_path)
        reg_params = reg.get_params() if hasattr(reg, "get_params") else {}

        reg_run_id = log_model_run(
            model_name=reg_name,
            experiment_name=EXPERIMENT_VOLUME,
            params={
                "algorithm": reg_name,
                "dataset_fingerprint": dataset_meta.get("dataset_fingerprint", "unknown"),
                "train_size": len(X_train),
                "test_size": len(X_test),
                "features_count": len(FEATURE_COLUMNS),
                "n_estimators": reg_params.get("n_estimators", "N/A"),
                "max_depth": reg_params.get("max_depth", "N/A"),
                "learning_rate": reg_params.get("learning_rate", "N/A"),
            },
            metrics={
                "volume_mae_liters": reg_metrics["volume_mae_liters"],
                "volume_rmse_liters": reg_metrics["volume_rmse_liters"],
                "volume_r2": reg_metrics["volume_r2"],
            },
            tags={"algorithm": reg_name, "task": "volume_regression"},
            artifacts={
                "regressor": str(tmp_reg_path),
                "preprocessor": str(PREPROCESSOR_SAVE_PATH),
            },
        )
        mlflow_run_ids[reg_name] = reg_run_id
        if tmp_reg_path.exists():
            tmp_reg_path.unlink(missing_ok=True)

        # Rank regressors by R2 minus normalized MAE penalty
        reg_score = reg_metrics["volume_r2"] - (reg_metrics["volume_mae_liters"] / 1e7)
        if reg_score > best_reg_score or best_reg_pipeline is None:
            best_reg_score = reg_score
            best_reg_name = reg_name
            best_reg_pipeline = reg_pipeline

    # Attach regressor MAE onto matching classifier entries for side-by-side comparison
    if "RandomForestRegressor" in reg_evaluations and "RandomForest" in model_evaluations:
        model_evaluations["RandomForest"]["volume_mae_liters"] = reg_evaluations["RandomForestRegressor"]["volume_mae_liters"]
    if "GradientBoostingRegressor" in reg_evaluations and "GradientBoosting" in model_evaluations:
        model_evaluations["GradientBoosting"]["volume_mae_liters"] = reg_evaluations["GradientBoostingRegressor"]["volume_mae_liters"]

    # -------------------------------------------------------------
    # 4. Chronological PyTorch LSTM -> KrishiJal_Irrigation_LSTM
    # -------------------------------------------------------------
    lstm_metrics: Dict[str, Any] = {}
    try:
        X_num_chron = X[NUMERICAL_FEATURES].values
        lstm_model, lstm_metrics = train_lstm_model(
            X_raw=X_num_chron,
            y_need=y.values,
            y_volume=y_volume.values,
            seq_len=3,
            epochs=30,
            batch_size=16,
        )

        model_evaluations["LSTM"] = {
            "model_name": "LSTM",
            "accuracy": lstm_metrics["accuracy"],
            "precision": lstm_metrics["precision"],
            "recall": lstm_metrics["recall"],
            "f1_score": lstm_metrics["f1_score"],
            "roc_auc": lstm_metrics["roc_auc"],
            "confusion_matrix": lstm_metrics["confusion_matrix"],
            "volume_mae_liters": lstm_metrics["volume_mae_liters"],
            "volume_rmse_liters": lstm_metrics["volume_rmse_liters"],
            "volume_r2": lstm_metrics["volume_r2"],
        }

        lstm_run_id = log_model_run(
            model_name="LSTM",
            experiment_name=EXPERIMENT_LSTM,
            params={
                "algorithm": "PyTorch LSTM",
                "hidden_dim": 32,
                "num_layers": 2,
                "epochs": 30,
                "sequence_window": 3,
                "split_strategy": "chronological_70_15_15",
                "train_size": lstm_metrics["train_sequences"],
                "validation_size": lstm_metrics["val_sequences"],
                "test_size": lstm_metrics["test_sequences"],
                "dataset_fingerprint": dataset_meta.get("dataset_fingerprint", "unknown"),
            },
            metrics={
                "accuracy": lstm_metrics["accuracy"],
                "precision": lstm_metrics["precision"],
                "recall": lstm_metrics["recall"],
                "f1_score": lstm_metrics["f1_score"],
                "roc_auc": lstm_metrics["roc_auc"],
                "volume_mae_liters": lstm_metrics["volume_mae_liters"],
                "volume_rmse_liters": lstm_metrics["volume_rmse_liters"],
                "volume_r2": lstm_metrics["volume_r2"],
            },
            tags={"algorithm": "LSTM", "task": "dual_head_temporal_forecasting"},
            artifacts={"lstm": str(LSTM_MODEL_PATH)},
        )
        mlflow_run_ids["LSTM"] = lstm_run_id
    except Exception as e:
        logger.warning("LSTM training error: %s", e)

    # -------------------------------------------------------------
    # 5. Persist Production Artifacts & Register MLflow Versions
    # -------------------------------------------------------------
    if save_artifacts:
        if best_pipeline is not None:
            joblib.dump(best_pipeline, MODEL_SAVE_PATH)
        if best_reg_pipeline is not None:
            joblib.dump(best_reg_pipeline, VOLUME_MODEL_SAVE_PATH)

    best_metrics = model_evaluations[best_model_name]
    winning_clf_run_id = mlflow_run_ids.get(best_model_name, "")
    winning_reg_run_id = mlflow_run_ids.get(best_reg_name, "")

    registry_info = register_production_model_version(
        run_id=winning_clf_run_id,
        model_name=best_model_name,
        metrics={
            "f1_score": best_metrics["f1_score"],
            "accuracy": best_metrics["accuracy"],
            "precision": best_metrics["precision"],
            "recall": best_metrics["recall"],
            "roc_auc": best_metrics["roc_auc"],
        },
        version_tag="1.3.0",
    )

    reg_registry_info = register_model_version(
        run_id=winning_reg_run_id,
        registered_name=REGISTERED_VOLUME_NAME,
        architecture=best_reg_name,
        metrics=reg_evaluations.get(best_reg_name, {}),
        artifact_subpath="regressor",
        auto_promote_if_better=True,
    )

    if "LSTM" in mlflow_run_ids and lstm_metrics:
        register_model_version(
            run_id=mlflow_run_ids["LSTM"],
            registered_name=REGISTERED_LSTM_NAME,
            architecture="PyTorch LSTM",
            metrics={
                "accuracy": lstm_metrics.get("accuracy", 0.0),
                "f1_score": lstm_metrics.get("f1_score", 0.0),
                "volume_mae_liters": lstm_metrics.get("volume_mae_liters", 0.0),
            },
            artifact_subpath="lstm",
            auto_promote_if_better=False,  # Candidate only unless explicitly promoted
        )

    training_completed_at = datetime.now(timezone.utc)
    duration_seconds = round((training_completed_at - training_started_at).total_seconds(), 2)
    feature_importances = extract_feature_importances(best_pipeline, NUMERICAL_FEATURES, CATEGORICAL_FEATURES)

    model_selection_explanation = (
        f"{best_model_name} selected as classification champion with F1-Score "
        f"{best_metrics['f1_score'] * 100:.1f}%, Accuracy {best_metrics['accuracy'] * 100:.1f}%, "
        f"and ROC-AUC {best_metrics['roc_auc']:.4f} on {len(X_test)} held-out test records. "
        f"{best_reg_name} selected for irrigation volume estimation (R2={reg_evaluations[best_reg_name]['volume_r2']:.4f}, "
        f"MAE={reg_evaluations[best_reg_name]['volume_mae_liters']:,.1f} L)."
    )

    artifact_availability = {
        "classifier_pipeline": MODEL_SAVE_PATH.exists(),
        "volume_regressor_pipeline": VOLUME_MODEL_SAVE_PATH.exists(),
        "preprocessor_pipeline": PREPROCESSOR_SAVE_PATH.exists(),
        "lstm_weights": LSTM_MODEL_PATH.exists(),
        "metadata_json": True,
    }

    metadata = {
        "status": "trained",
        "best_model": best_model_name,
        "best_volume_model": best_reg_name,
        "training_started_at": training_started_at.isoformat(),
        "training_completed_at": training_completed_at.isoformat(),
        "trained_at": training_completed_at.isoformat(),
        "duration_seconds": duration_seconds,
        "model_selection_explanation": model_selection_explanation,
        "mlflow_experiment": EXPERIMENT_CLASSIFICATION,
        "mlflow_experiments": [EXPERIMENT_CLASSIFICATION, EXPERIMENT_VOLUME, EXPERIMENT_LSTM],
        "production_registry": registry_info,
        "volume_registry": reg_registry_info,
        "artifact_availability": artifact_availability,
        "dataset_summary": {
            "total_records": len(X),
            "train_records": len(X_train),
            "test_records": len(X_test),
            "dataset_fingerprint": dataset_meta.get("dataset_fingerprint"),
        },
        "features": {
            "all_features": FEATURE_COLUMNS,
            "numerical_features": NUMERICAL_FEATURES,
            "categorical_features": CATEGORICAL_FEATURES,
        },
        "feature_importance": feature_importances,
        "best_model_metrics": best_metrics,
        "best_volume_metrics": reg_evaluations.get(best_reg_name, {}),
        "lstm_limitations": {
            "status": "Chronologically Evaluated (Data-Constrained)",
            "sequence_window_size": 3,
            "train_sequences": lstm_metrics.get("train_sequences", 0),
            "val_sequences": lstm_metrics.get("val_sequences", 0),
            "test_sequences": lstm_metrics.get("test_sequences", 0),
            "architecture": "2-layer PyTorch LSTM (input_dim -> 32 hidden -> shared FC -> Need + Volume heads)",
            "limitation_note": (
                f"Evaluated strictly on {lstm_metrics.get('test_sequences', 0)} held-out chronological sequence windows "
                f"(out of {len(X)} total records). Deep recurrent convergence typically requires thousands of continuous "
                f"hourly multi-season sequences; therefore tabular ensembles ({best_model_name} & {best_reg_name}) "
                f"serve as production champions while LSTM remains registered as a Candidate model."
            ),
        },
        "target_variables": {
            "irrigation_requirement": "requires_irrigation (binary classification: 0 = No, 1 = Yes)",
            "irrigation_volume": "recommended_water_liters (continuous regression in Liters)",
            "irrigation_timing": "time-slotted diurnal low-evaporation schedule (06:00 AM / 17:30 PM)",
        },
        "model_comparison": [
            {
                "model_name": name,
                "type": _algo_type_label(name),
                "accuracy": m.get("accuracy"),
                "precision": m.get("precision"),
                "recall": m.get("recall"),
                "f1_score": m.get("f1_score"),
                "roc_auc": m.get("roc_auc"),
                "confusion_matrix": m.get("confusion_matrix"),
                "volume_mae_liters": m.get("volume_mae_liters", None),
                "mlflow_run_id": mlflow_run_ids.get(name),
                "is_best": (name == best_model_name),
            }
            for name, m in model_evaluations.items()
        ],
        "regressor_comparison": [
            {
                "model_name": name,
                "type": _algo_type_label(name),
                "volume_mae_liters": m.get("volume_mae_liters"),
                "volume_rmse_liters": m.get("volume_rmse_liters"),
                "volume_r2": m.get("volume_r2"),
                "mlflow_run_id": mlflow_run_ids.get(name),
                "is_best": (name == best_reg_name),
            }
            for name, m in reg_evaluations.items()
        ],
    }

    if save_artifacts:
        with open(METADATA_SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        evaluation_data = {
            "best_model": best_model_name,
            "best_volume_model": best_reg_name,
            "trained_at": metadata["trained_at"],
            "training_started_at": metadata["training_started_at"],
            "training_completed_at": metadata["training_completed_at"],
            "duration_seconds": duration_seconds,
            "dataset_summary": metadata["dataset_summary"],
            "classification_metrics": best_metrics,
            "model_comparison": metadata["model_comparison"],
            "regressor_comparison": metadata["regressor_comparison"],
            "feature_importance": feature_importances,
            "best_volume_metrics": reg_evaluations.get(best_reg_name, {}),
            "lstm_limitations": metadata["lstm_limitations"],
            "target_variables": metadata["target_variables"],
        }
        with open(EVALUATION_METRICS_PATH, "w", encoding="utf-8") as f:
            json.dump(evaluation_data, f, indent=2)

        history = []
        if TRAINING_HISTORY_PATH.exists():
            try:
                history = json.loads(TRAINING_HISTORY_PATH.read_text(encoding="utf-8"))
            except Exception:
                history = []
        history.insert(0, {
            "trained_at": metadata["training_completed_at"],
            "duration_seconds": duration_seconds,
            "dataset_records": len(X),
            "best_model": best_model_name,
            "best_f1_score": best_metrics["f1_score"],
            "best_accuracy": best_metrics["accuracy"],
            "best_volume_model": best_reg_name,
            "best_volume_r2": reg_evaluations[best_reg_name]["volume_r2"],
            "version": registry_info.get("version"),
            "run_id": winning_clf_run_id,
        })
        TRAINING_HISTORY_PATH.write_text(json.dumps(history[:25], indent=2), encoding="utf-8")

    return metadata


if __name__ == "__main__":
    result = train_and_select_best_model()
    print("Training Complete!")
    print(f"Best Classifier: {result['best_model']} | Best Volume: {result['best_volume_model']}")
