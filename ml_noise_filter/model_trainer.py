"""Group-aware model training preventing circuit/mutant data leakage."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from ml_noise_filter.feature_extractor import FEATURE_COLUMNS
from ml_noise_filter.noise_classifier import SUPPORTED_ML_MODELS, build_estimator


@dataclass
class TrainedFilterBundle:
    """Trained fault and noise models along with strict group-split datasets."""

    model_name: str
    fault_model: Any
    noise_model: Any
    train_df: pd.DataFrame
    test_df: pd.DataFrame
    feature_columns: list[str]
    train_groups: set[str]
    test_groups: set[str]


def split_dataset_by_group(
    df: pd.DataFrame,
    test_size: float = 0.30,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataset strictly at group_id (circuit+mutant/control) level to prevent leakage."""
    if df.empty or df["group_id"].nunique() < 2:
        raise ValueError("Dataset must contain at least 2 distinct group_id values for splitting.")

    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=int(seed))
    # Try multiple seeds if a split accidentally leaves only 1 class in train or test
    for offset in range(15):
        sp = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=int(seed) + offset)
        train_idx, test_idx = next(sp.split(df, df["is_faulty"], groups=df["group_id"]))
        tr = df.iloc[train_idx].reset_index(drop=True)
        te = df.iloc[test_idx].reset_index(drop=True)
        if (
            tr["is_faulty"].nunique() == 2
            and te["is_faulty"].nunique() == 2
            and tr["is_noisy"].nunique() == 2
            and te["is_noisy"].nunique() == 2
        ):
            return tr, te

    train_idx, test_idx = next(splitter.split(df, df["is_faulty"], groups=df["group_id"]))
    return df.iloc[train_idx].reset_index(drop=True), df.iloc[test_idx].reset_index(drop=True)


def train_models(
    df: pd.DataFrame,
    models: Sequence[str] | None = None,
    test_size: float = 0.30,
    seed: int = 42,
) -> dict[str, TrainedFilterBundle]:
    """Train fault and noise classifiers on strictly separated group splits."""
    train_df, test_df = split_dataset_by_group(df, test_size=test_size, seed=seed)
    train_groups = set(train_df["group_id"].astype(str))
    test_groups = set(test_df["group_id"].astype(str))
    if train_groups & test_groups:
        raise RuntimeError("Data leakage detected between training and testing groups.")

    X_train = train_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_fault_train = train_df["is_faulty"].to_numpy(dtype=int)
    y_noise_train = train_df["is_noisy"].to_numpy(dtype=int)

    bundles: dict[str, TrainedFilterBundle] = {}
    for m_name in list(models or SUPPORTED_ML_MODELS):
        fault_est = build_estimator(m_name, seed=seed)
        noise_est = build_estimator(m_name, seed=seed)
        fault_est.fit(X_train, y_fault_train)
        noise_est.fit(X_train, y_noise_train)
        bundles[m_name] = TrainedFilterBundle(
            model_name=m_name,
            fault_model=fault_est,
            noise_model=noise_est,
            train_df=train_df,
            test_df=test_df,
            feature_columns=list(FEATURE_COLUMNS),
            train_groups=train_groups,
            test_groups=test_groups,
        )
    return bundles
