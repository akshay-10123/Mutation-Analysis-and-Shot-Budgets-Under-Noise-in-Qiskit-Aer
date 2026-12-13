"""Dual-head scikit-learn classifiers for independent fault and noise prediction."""

from __future__ import annotations

from typing import Any

from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

SUPPORTED_ML_MODELS = ("logistic_regression", "random_forest", "gradient_boosting")


def build_estimator(model_name: str, seed: int = 42) -> Any:
    """Instantiate a scikit-learn classifier pipeline by canonical name."""
    name = model_name.strip().lower()
    if name == "logistic_regression":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, random_state=int(seed))),
            ]
        )
    if name == "random_forest":
        return RandomForestClassifier(
            n_estimators=150,
            max_depth=10,
            random_state=int(seed),
            n_jobs=1,
        )
    if name == "gradient_boosting":
        return GradientBoostingClassifier(
            n_estimators=120,
            learning_rate=0.08,
            max_depth=3,
            random_state=int(seed),
        )
    raise ValueError(
        f"Unsupported ML model '{model_name}'. Choose from {SUPPORTED_ML_MODELS}."
    )
