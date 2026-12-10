"""Unified CLI entry point for the Quantum Testing Framework."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from analysis.report_generator import generate_markdown_report
from config_loader import get_logger, load_config, resolve_path
from experiments.run_mutation_experiment import run_mutation_experiment
from experiments.run_noise_experiment import run_noise_experiment
from experiments.run_shot_experiment import run_shot_experiment

logger = get_logger("main")


def main() -> None:
    cfg = load_config()
    parser = argparse.ArgumentParser(
        description="Testing Quantum Programs: Mutation Analysis and Shot Budgets Under Noise"
    )
    parser.add_argument(
        "--experiment",
        choices=["all", "mutation", "shot", "noise"],
        default="all",
        help="Which experimental suite to execute.",
    )
    parser.add_argument(
        "--mode",
        choices=["quick", "full"],
        default=cfg["project"].get("mode", "quick"),
        help="Quick mode (laptop-friendly) or full research mode.",
    )
    parser.add_argument(
        "--circuit",
        type=str,
        default=None,
        help="Optional single circuit (bell_state, ghz_state, quantum_teleportation).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=int(cfg["project"].get("random_seed", 42)),
        help="Deterministic random seed.",
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Launch the Streamlit research dashboard.",
    )
    args = parser.parse_args()

    if args.dashboard:
        app_path = resolve_path("dashboard/app.py")
        logger.info("Launching Streamlit dashboard at %s", app_path)
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(app_path)], check=True)
        return

    circuits = [args.circuit] if args.circuit else None
    mut_df = shot_df = noise_df = None

    if args.experiment in ("all", "mutation"):
        mut_df = run_mutation_experiment(circuits=circuits, mode=args.mode, seed=args.seed)

    if args.experiment in ("all", "shot"):
        shot_df = run_shot_experiment(circuits=circuits, mode=args.mode, seed=args.seed)

    if args.experiment in ("all", "noise"):
        noise_df = run_noise_experiment(circuits=circuits, mode=args.mode, seed=args.seed)

    if args.experiment == "all":
        report_path = Path("docs/experiment_results.md")
        generate_markdown_report(
            mutation_df=mut_df,
            shot_df=shot_df,
            noise_df=noise_df,
            output_path=report_path,
        )
        logger.info("Generated integrated experiment summary at %s", report_path)


if __name__ == "__main__":
    main()
