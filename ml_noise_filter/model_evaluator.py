"""Benchmarking ML noise filters against the statistical oracle baseline."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

from ml_noise_filter.feature_extractor import FEATURE_COLUMNS
from ml_noise_filter.model_trainer import TrainedFilterBundle


def _eval_binary(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    det_rate = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    return {
        "tp": int(tp),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "detection_rate": det_rate,
        "false_alarm_rate": fpr,
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1_score": float(f1_score(y_true, y_pred, zero_division=0)),
    }


def evaluate_ml_vs_oracle(
    bundles: dict[str, TrainedFilterBundle],
    fault_threshold: float = 0.50,
) -> pd.DataFrame:
    """Compare statistical oracle baseline vs. all trained ML models on held-out test split."""
    if not bundles:
        return pd.DataFrame()

    first_bundle = next(iter(bundles.values()))
    test_df = first_bundle.test_df
    y_fault = test_df["is_faulty"].to_numpy(dtype=int)
    y_noise = test_df["is_noisy"].to_numpy(dtype=int)
    X_test = test_df[FEATURE_COLUMNS].to_numpy(dtype=float)

    rows: list[dict[str, Any]] = []

    # 1. Statistical Oracle baseline (flags anomaly whenever stat_p_value < 0.05)
    t0 = time.perf_counter()
    oracle_pred = test_df["oracle_flagged"].to_numpy(dtype=int)
    oracle_time = time.perf_counter() - t0
    oracle_m = _eval_binary(y_fault, oracle_pred)
    rows.append(
        {
            "method": "Statistical_Oracle_Baseline",
            "subset": "all_test",
            "test_samples": len(test_df),
            **oracle_m,
            "noise_accuracy": 0.0,
            "noise_f1": 0.0,
            "inference_time_s": float(oracle_time),
        }
    )

    # Also evaluate noisy-only subset for oracle baseline (where false alarms typically spike)
    noisy_mask = y_noise == 1
    if np.any(noisy_mask):
        om_noisy = _eval_binary(y_fault[noisy_mask], oracle_pred[noisy_mask])
        rows.append(
            {
                "method": "Statistical_Oracle_Baseline",
                "subset": "noisy_only",
                "test_samples": int(np.sum(noisy_mask)),
                **om_noisy,
                "noise_accuracy": 0.0,
                "noise_f1": 0.0,
                "inference_time_s": float(oracle_time),
            }
        )

    # 2. ML Models
    for m_name, bundle in bundles.items():
        t_inf0 = time.perf_counter()
        p_fault = bundle.fault_model.predict_proba(X_test)[:, 1]
        pred_fault = (p_fault >= fault_threshold).astype(int)
        pred_noise = bundle.noise_model.predict(X_test)
        inf_time = time.perf_counter() - t_inf0

        m_all = _eval_binary(y_fault, pred_fault)
        noise_acc = float(accuracy_score(y_noise, pred_noise))
        noise_f1 = float(f1_score(y_noise, pred_noise, zero_division=0))

        rows.append(
            {
                "method": f"ML_{m_name}",
                "subset": "all_test",
                "test_samples": len(test_df),
                **m_all,
                "noise_accuracy": noise_acc,
                "noise_f1": noise_f1,
                "inference_time_s": float(inf_time),
            }
        )

        if np.any(noisy_mask):
            m_noisy = _eval_binary(y_fault[noisy_mask], pred_fault[noisy_mask])
            rows.append(
                {
                    "method": f"ML_{m_name}",
                    "subset": "noisy_only",
                    "test_samples": int(np.sum(noisy_mask)),
                    **m_noisy,
                    "noise_accuracy": float(accuracy_score(y_noise[noisy_mask], pred_noise[noisy_mask])),
                    "noise_f1": float(f1_score(y_noise[noisy_mask], pred_noise[noisy_mask], zero_division=0)),
                    "inference_time_s": float(inf_time),
                }
            )

    return pd.DataFrame(rows)
