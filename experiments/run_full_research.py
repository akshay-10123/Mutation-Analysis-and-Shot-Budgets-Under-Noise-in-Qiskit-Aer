"""Master research pipeline executing all experiments, manifests, reports, and figures."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.report_generator import generate_markdown_report
from config_loader import get_logger, load_config
from experiments.run_benchmark_experiment import run_benchmark_experiment
from experiments.run_coverage_experiment import run_coverage_experiment
from experiments.run_ml_experiment import run_ml_experiment
from experiments.run_muskit_comparison import run_muskit_comparison
from experiments.run_mutation_experiment import run_mutation_experiment
from experiments.run_noise_experiment import run_noise_experiment
from experiments.run_shot_experiment import run_shot_experiment
from reproducibility.environment_report import build_environment_report
from reproducibility.random_seed_manager import set_global_seeds

logger = get_logger("run_full_research")


def run_full_research(mode: str = "quick", seed: int = 42) -> None:
    """Execute the complete research pipeline end-to-end with one command."""
    set_global_seeds(seed)
    cfg = load_config()
    logger.info("Starting full research pipeline (mode=%s, seed=%d)", mode, seed)

    build_environment_report(output_path="docs/environment_report.md")
    mut_df = run_mutation_experiment(mode=mode, seed=seed)
    shot_budgets = (
        [100, 250, 500, 1000, 2000]
        if mode == "quick"
        else list(cfg["simulation"]["available_shot_budgets"])
    )
    shot_df = run_shot_experiment(mode=mode, seed=seed, shot_budgets=shot_budgets)
    noise_df = run_noise_experiment(mode=mode, seed=seed)
    run_benchmark_experiment(mode=mode, seed=seed)
    run_coverage_experiment(mode=mode, seed=seed)
    run_muskit_comparison(mode=mode, seed=seed)
    run_ml_experiment(mode=mode, seed=seed)

    generate_markdown_report(
        mutation_df=mut_df,
        shot_df=shot_df,
        noise_df=noise_df,
        output_path="docs/experiment_results.md",
    )
    logger.info("Completed full research pipeline cleanly.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Complete Quantum Software Testing Research Suite")
    parser.add_argument("--mode", choices=["quick", "full"], default="quick")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_full_research(mode=args.mode, seed=args.seed)


if __name__ == "__main__":
    main()
