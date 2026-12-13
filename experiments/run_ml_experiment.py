"""Executable ML-based noise filter vs. statistical oracle experiment."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.report_generator import export_dataframe_csv
from config_loader import get_logger, resolve_path
from ml_noise_filter.dataset_generator import generate_ml_dataset
from ml_noise_filter.model_evaluator import evaluate_ml_vs_oracle
from ml_noise_filter.model_trainer import train_models
from reproducibility.experiment_manifest import create_manifest

logger = get_logger("run_ml_experiment")


def run_ml_experiment(
    mode: str = "quick",
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate group-split quantum noise/fault dataset, train 3 ML models, and benchmark."""
    if mode == "quick":
        budgets = [250, 500, 1000]
        mutants_per_circuit = 8
        control_repeats = 4
    else:
        budgets = [100, 250, 500, 1000, 2000, 5000]
        mutants_per_circuit = 14
        control_repeats = 8

    logger.info("Generating ML noise/fault dataset (mode=%s)...", mode)
    dataset_df = generate_ml_dataset(
        shot_budgets=budgets,
        mutants_per_circuit=mutants_per_circuit,
        control_repeats=control_repeats,
        seed=seed,
    )
    export_dataframe_csv(dataset_df, "results/ml_dataset.csv")

    bundles = train_models(dataset_df, test_size=0.30, seed=seed)
    eval_df = evaluate_ml_vs_oracle(bundles)
    export_dataframe_csv(eval_df, "results/ml_filter_results.csv")

    fig_path = resolve_path("results/figures/ml_vs_oracle_comparison.png")
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    all_test = eval_df[eval_df["subset"] == "all_test"]
    methods = all_test["method"].tolist()
    x = np.arange(len(methods))
    w = 0.25

    fig, ax = plt.subplots(figsize=(10.0, 5.0))
    ax.bar(x - w, all_test["detection_rate"], w, label="Detection Rate (Recall)", color="#2ca02c")
    ax.bar(x, all_test["false_alarm_rate"], w, label="False Alarm Rate (FPR)", color="#d62728")
    ax.bar(x + w, all_test["f1_score"], w, label="F1 Score", color="#1f77b4")
    ax.set_xticks(x)
    ax.set_xticklabels(methods, rotation=15)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Score / Rate")
    ax.set_title("ML Noise Filter Models vs. Statistical Oracle Baseline (Held-Out Group Split)")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(fig_path, dpi=150)
    plt.close(fig)

    create_manifest(
        experiment_type="ml_noise_filter",
        random_seed=seed,
        parameters={"mode": mode, "budgets": budgets, "mutants_per_circuit": mutants_per_circuit},
        artifacts=["results/ml_dataset.csv", "results/ml_filter_results.csv", str(fig_path)],
    ).save()
    return dataset_df, eval_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ML Noise Filter Experiment")
    parser.add_argument("--mode", choices=["quick", "full"], default="quick")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_ml_experiment(mode=args.mode, seed=args.seed)


if __name__ == "__main__":
    main()
