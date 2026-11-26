"""
KrishiJal Machine Learning Package.
Provides dataset preparation, multi-algorithm training, evaluation, and inference.
"""
from app.ml.dataset_builder import build_ml_dataset, get_dataset_summary
from app.ml.dataset_loader import load_dataset, get_train_test_splits
from app.ml.preprocessing import build_pipeline, build_preprocessor
from app.ml.train_model import train_and_select_best_model
from app.ml.predict import predict_from_features, predict_for_field, get_model_metadata

__all__ = [
    "build_ml_dataset",
    "get_dataset_summary",
    "load_dataset",
    "get_train_test_splits",
    "build_pipeline",
    "build_preprocessor",
    "train_and_select_best_model",
    "predict_from_features",
    "predict_for_field",
    "get_model_metadata",
]
