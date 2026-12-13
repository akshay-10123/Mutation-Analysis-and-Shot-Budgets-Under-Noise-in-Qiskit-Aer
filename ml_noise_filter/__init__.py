"""ML-based noise vs. program fault filtering package."""

from ml_noise_filter.dataset_generator import generate_ml_dataset
from ml_noise_filter.feature_extractor import FEATURE_COLUMNS, extract_features
from ml_noise_filter.model_evaluator import evaluate_ml_vs_oracle
from ml_noise_filter.model_trainer import TrainedFilterBundle, split_dataset_by_group, train_models
from ml_noise_filter.noise_classifier import SUPPORTED_ML_MODELS, build_estimator
from ml_noise_filter.noise_filter import FilterDecision, MLNoiseFilter

__all__ = [
    "FEATURE_COLUMNS",
    "FilterDecision",
    "MLNoiseFilter",
    "SUPPORTED_ML_MODELS",
    "TrainedFilterBundle",
    "build_estimator",
    "evaluate_ml_vs_oracle",
    "extract_features",
    "generate_ml_dataset",
    "split_dataset_by_group",
    "train_models",
]
