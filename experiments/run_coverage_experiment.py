"""Executable Quito-style coverage vs. baseline mutation detection experiment."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.report_generator import export_dataframe_csv
from benchmarks.benchmark_loader import list_student_programs
from config_loader import get_logger, resolve_path
from reproducibility.experiment_manifest import create_manifest
from test_generation.coverage.coverage_analyzer import compare_coverage_vs_baseline

logger = get_logger("run_coverage_experiment")


def run_coverage_experiment(
    mode: str = "quick",
    seed: int = 42,
) -> pd.DataFrame:
    """Compare Baseline, Quito_OC, Quito_IC, and Quito_IOC across student programs."""
    programs = list_student_programs()
    if mode == "quick":
        programs = programs[:5]
        num_mutants = 6
        shots_per_input = 400
    else:
        num_mutants = 12
        shots_per_input = 1000

    frames = []
    for idx, prog in enumerate(programs):
        logger.info("Running coverage comparison on %s...", prog.program_id)
        df = compare_coverage_vs_baseline(
            program=prog,
            num_mutants=num_mutants,
            shots_per_input=shots_per_input,
            seed=seed + idx * 50,
        )
        frames.append(df)

    cov_df = pd.concat(frames, ignore_index=True)
    export_dataframe_csv(cov_df, "results/coverage_results.csv")

    fig_path = resolve_path("results/figures/coverage_comparison.png")
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    agg = cov_df.groupby("strategy", as_index=False)[
        ["mutation_score", "total_shots_cost", "input_coverage", "output_coverage", "input_output_coverage"]
    ].mean()

    fig, ax1 = plt.subplots(figsize=(8.5, 4.8))
    bars = ax1.bar(agg["strategy"], agg["mutation_score"], color="#1f77b4", alpha=0.85, label="Mean Mutation Score (%)")
    ax1.set_ylabel("Mean Mutation Score (%)", color="#1f77b4")
    ax1.set_ylim(0, 112)
    for bar, v in zip(bars, agg["mutation_score"]):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 2.0, f"{v:.1f}%", ha="center", fontsize=9)

    ax2 = ax1.twinx()
    ax2.plot(agg["strategy"], agg["total_shots_cost"], "-o", color="#d62728", linewidth=2, label="Mean Total Shots Cost")
    ax2.set_ylabel("Mean Shot Cost", color="#d62728")

    ax1.set_title("Quito-Style Coverage Strategies vs. Baseline: Mutation Score & Cost")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(fig_path, dpi=150)
    plt.close(fig)

    create_manifest(
        experiment_type="coverage",
        random_seed=seed,
        parameters={"mode": mode, "num_mutants": num_mutants, "shots_per_input": shots_per_input},
        artifacts=["results/coverage_results.csv", str(fig_path)],
    ).save()
    return cov_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Quito-Style Coverage Experiment")
    parser.add_argument("--mode", choices=["quick", "full"], default="quick")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_coverage_experiment(mode=args.mode, seed=args.seed)


if __name__ == "__main__":
    main()
