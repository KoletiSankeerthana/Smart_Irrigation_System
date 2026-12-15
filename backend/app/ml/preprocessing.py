"""
Scikit-learn preprocessing pipelines and column transformations for KrishiJal ML.
Includes outlier clipping, median/constant imputation, numerical scaling,
and one-hot categorical encoding.
"""
from typing import Optional
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer

from app.ml.dataset_loader import NUMERICAL_FEATURES, CATEGORICAL_FEATURES


class QuantileOutlierClipper(BaseEstimator, TransformerMixin):
    """Clips extreme numerical spikes to training-set quantile bounds (1st..99th percentile)
    fitted strictly on the training fold to prevent test-set leakage.
    """

    def __init__(self, lower_quantile: float = 0.01, upper_quantile: float = 0.99):
        self.lower_quantile = lower_quantile
        self.upper_quantile = upper_quantile
        self.lower_bounds_: Optional[np.ndarray] = None
        self.upper_bounds_: Optional[np.ndarray] = None

    def fit(self, X, y=None):
        arr = np.asarray(X, dtype=float)
        self.lower_bounds_ = np.nanquantile(arr, self.lower_quantile, axis=0)
        self.upper_bounds_ = np.nanquantile(arr, self.upper_quantile, axis=0)
        return self

    def transform(self, X):
        arr = np.asarray(X, dtype=float)
        if self.lower_bounds_ is None or self.upper_bounds_ is None:
            return arr
        return np.clip(arr, self.lower_bounds_, self.upper_bounds_)


def build_preprocessor() -> ColumnTransformer:
    """
    Constructs a ColumnTransformer that:
    1. Imputes, clips outliers, and scales numerical telemetry and agronomic features.
    2. Imputes and one-hot encodes categorical crop, soil, and stage features.
    """
    numerical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("clipper", QuantileOutlierClipper(lower_quantile=0.01, upper_quantile=0.99)),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="Unknown")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
            ),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numerical_transformer, NUMERICAL_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )

    return preprocessor


def build_pipeline(classifier) -> Pipeline:
    """
    Wraps preprocessor and estimator into an atomic Scikit-learn Pipeline.
    Prevents data leakage by fitting preprocessing solely on the training fold.
    """
    preprocessor = build_preprocessor()
    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", classifier),
        ]
    )
