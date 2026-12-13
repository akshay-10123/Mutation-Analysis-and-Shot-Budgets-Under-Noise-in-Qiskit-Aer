"""Executable shot budget reliability and optimizer experiment."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.report_generator import export_dataframe_csv
from circuits.circuit_loader import SUPPORTED_CIRCUITS
from config_loader import get_logger, load_config
from database.db_manager import DatabaseManager
from shot_analysis.shot_experiment import run_shot_budget_experiment
from shot_analysis.shot_optimizer import optimize_shot_budget
from visualization.shot_plots import (
    save_confusion_matrix_plot,
    save_shots_vs_execution_time_plot,
    save_shots_vs_reliability_plot,
)

logger = get_logger("run_shot_experiment")


def run_shot_experiment(
    circuits: Sequence[str] | None = None,
    mode: str | None = None,
    noise_model: str = "ideal",
    noise_probability: float = 0.0,
    seed: int | None = None,
    shot_budgets: Sequence[int] | None = None,
) -> pd.DataFrame:
    """Execute shot budget sweeps across circuits and persist CSV/DB/figures."""
    cfg = load_config()
    eff_mode = mode or cfg["project"].get("mode", "quick")
    eff_seed = int(seed if seed is not None else cfg["project"].get("random_seed", 42))
    budgets = (
        list(shot_budgets)
        if shot_budgets is not None
        else (
            cfg["simulation"]["quick_shot_budgets"]
            if eff_mode == "quick"
            else cfg["simulation"]["available_shot_budgets"]
        )
    )
    trials = int(
        cfg["shot_analysis"].get("quick_trials" if eff_mode == "quick" else "full_trials", 5)
    )
    num_mutants = int(
        cfg["mutation_testing"].get(
            "quick_mutants_per_circuit" if eff_mode == "quick" else "full_mutants_per_circuit",
            12,
        )
    )
    target_rel = float(cfg["shot_analysis"].get("reliability_target", 0.90))
    target_circuits = list(circuits) if circuits else list(SUPPORTED_CIRCUITS)

    db = DatabaseManager()
    summary_frames: list[pd.DataFrame] = []

    for c_idx, cname in enumerate(target_circuits):
        try:
            logger.info(
                "Running shot budget experiment for %s (mode=%s, budgets=%s, trials=%d, noise=%s)",
                cname,
                eff_mode,
                budgets,
                trials,
                noise_model,
            )
            s_df, _ = run_shot_budget_experiment(
                circuit_name=cname,
                shot_budgets=budgets,
                num_mutants=num_mutants,
                trials=trials,
                noise_model=noise_model,
                noise_probability=noise_probability,
                seed=eff_seed + c_idx * 100,
            )
            max_fpr = float(cfg["shot_analysis"].get("max_false_alarm_rate", 0.05))
            opt = optimize_shot_budget(
                s_df, target_reliability=target_rel, max_false_alarm_rate=max_fpr, require_ci_bounds=False
            )
            opt_ci = optimize_shot_budget(
                s_df, target_reliability=target_rel, max_false_alarm_rate=max_fpr, require_ci_bounds=True
            )
            logger.info("%s optimization (point): %s", cname, opt.explanation)
            logger.info("%s optimization (95%% CI): %s", cname, opt_ci.explanation)
            summary_frames.append(s_df)

            records = []
            for _, row in s_df.iterrows():
                records.append(
                    {
                        "experiment_id": f"SHOT_{cname}_{int(row['shots'])}_{noise_model}_{noise_probability}_{trials}_{eff_seed}_ext",
                        "experiment_type": "shot_analysis",
                        "circuit_name": cname,
                        "mutation_type": "all_operators",
                        "mutant_id": f"SET_{num_mutants}",
                        "shot_count": int(row["shots"]),
                        "noise_model": noise_model,
                        "noise_probability": float(noise_probability),
                        "random_seed": eff_seed + c_idx * 100,
                        "test_outcome": "TARGET_MET" if opt.target_met and int(row["shots"]) == opt.optimal_shots else "EVALUATED",
                        "mutation_classification": "AGGREGATE",
                        "mutation_score": 0.0,
                        "detection_accuracy": float(row["detection_accuracy"]),
                        "execution_time": float(row["mean_execution_time_s"]),
                        "statistical_results": {
                            "ci_low": float(row["accuracy_ci_low"]),
                            "ci_high": float(row["accuracy_ci_high"]),
                            "detection_rate": float(row.get("detection_rate", row["recall"])),
                            "detection_ci_low": float(row.get("detection_ci_low", 0.0)),
                            "detection_ci_high": float(row.get("detection_ci_high", 0.0)),
                            "fpr": float(row["false_positive_rate"]),
                            "fpr_ci_low": float(row.get("fpr_ci_low", 0.0)),
                            "fpr_ci_high": float(row.get("fpr_ci_high", 0.0)),
                            "fnr": float(row["false_negative_rate"]),
                            "tp": int(row["tp"]),
                            "tn": int(row["tn"]),
                            "fp": int(row["fp"]),
                            "fn": int(row["fn"]),
                        },
                    }
                )
            db.save_experiments_batch(records, on_duplicate="skip")
        except Exception as exc:
            logger.error("Shot experiment failed for %s: %s", cname, exc, exc_info=True)

    if not summary_frames:
        return pd.DataFrame()

    full_df = pd.concat(summary_frames, ignore_index=True)
    csv_path = export_dataframe_csv(full_df, cfg["storage"]["shot_csv"])
    fig_dir = Path(cfg["storage"]["figures_dir"])

    agg_df = full_df.groupby("shots", as_index=False).agg(
        detection_accuracy=("detection_accuracy", "mean"),
        accuracy_ci_low=("accuracy_ci_low", "mean"),
        accuracy_ci_high=("accuracy_ci_high", "mean"),
        false_positive_rate=("false_positive_rate", "mean"),
        false_negative_rate=("false_negative_rate", "mean"),
        mean_execution_time_s=("mean_execution_time_s", "mean"),
    )
    save_shots_vs_reliability_plot(agg_df, fig_dir / "shots_vs_reliability.png")
    save_shots_vs_execution_time_plot(agg_df, fig_dir / "shots_vs_execution_time.png")
    save_confusion_matrix_plot(
        tp=int(full_df["tp"].sum()),
        tn=int(full_df["tn"].sum()),
        fp=int(full_df["fp"].sum()),
        fn=int(full_df["fn"].sum()),
        output_path=fig_dir / "confusion_matrix.png",
    )
    logger.info("Saved shot CSV to %s and figures to %s", csv_path, fig_dir)
    return full_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Quantum Shot Budget Experiment")
    parser.add_argument("--mode", choices=["quick", "full"], default=None)
    parser.add_argument("--circuit", type=str, default=None)
    parser.add_argument("--noise-model", type=str, default="ideal")
    parser.add_argument("--noise-prob", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    circuits = [args.circuit] if args.circuit else None
    run_shot_experiment(
        circuits=circuits,
        mode=args.mode,
        noise_model=args.noise_model,
        noise_probability=args.noise_prob,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
