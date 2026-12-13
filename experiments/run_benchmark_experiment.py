"""Executable benchmark experiment: 20 Bugs4Q cases + 10 student quantum programs."""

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
from benchmarks.benchmark_loader import list_student_programs, load_bugs4q_metadata
from benchmarks.bugs4q.runner import run_all_bugs4q_verifications
from config_loader import get_logger, load_config, resolve_path
from database.db_manager import DatabaseManager
from mutation_testing.mutation_engine import MutationEngine
from reproducibility.experiment_manifest import create_manifest
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle

logger = get_logger("run_benchmark_experiment")


def run_benchmark_experiment(
    mode: str | None = None,
    seed: int | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Verify all 20 Bugs4Q bug/fix pairs and test all 10 student quantum programs."""
    cfg = load_config()
    eff_mode = mode or cfg["project"].get("mode", "quick")
    eff_seed = int(seed if seed is not None else cfg["project"].get("random_seed", 42))
    shots = 500 if eff_mode == "quick" else 2000
    num_mutants = 6 if eff_mode == "quick" else 12

    db = DatabaseManager()

    # 1. Bugs4Q 20 real bugs verification
    meta_df = load_bugs4q_metadata()
    logger.info("Verifying %d Bugs4Q cases across modern & historical environments...", len(meta_df))
    b4q_df = run_all_bugs4q_verifications(meta_df, prefer_recommended_env=True)
    export_dataframe_csv(b4q_df, "results/bugs4q_results.csv")

    for _, row in b4q_df.iterrows():
        db.save_experiment(
            {
                "experiment_id": f"B4Q_{row['bug_id']}_{row['environment_used']}",
                "experiment_type": "bugs4q_benchmark",
                "circuit_name": str(row["bug_id"]),
                "mutation_type": str(row["issue_id"]),
                "mutant_id": str(row["original_qiskit_version"]),
                "shot_count": 0,
                "noise_model": str(row["environment_used"]),
                "noise_probability": 0.0,
                "random_seed": eff_seed,
                "test_outcome": str(row["reproduction_status"]),
                "mutation_classification": str(row["compatibility_status"]),
                "mutation_score": 0.0,
                "detection_accuracy": 1.0 if row["reproduction_status"] == "REPRODUCED" else 0.0,
                "execution_time": 0.0,
                "statistical_results": row.to_dict(),
            },
            on_duplicate="skip",
        )

    # 2. 10 Student quantum programs: oracle verification + mutation score
    oracle = QuantumTestOracle(alpha=0.05, seed=eff_seed)
    engine = MutationEngine(seed=eff_seed)
    student_rows = []
    for idx, prog in enumerate(list_student_programs()):
        inp = prog.valid_inputs[0]
        qc = prog.build(inp)
        exp_dist = prog.get_expected_distribution(inp)
        sim = run_simulation(qc, shots=shots, noise_model="ideal", seed=eff_seed + idx)
        oracle_res = oracle.evaluate_against_expected(sim.counts, exp_dist, seed=eff_seed + idx)
        camp = engine.run_campaign(
            original_circuit=qc,
            num_mutants=num_mutants,
            shots=shots,
            seed=eff_seed + idx,
            expected_distribution=exp_dist,
            correction_method="holm",
        )
        student_rows.append(
            {
                "program_id": prog.program_id,
                "name": prog.name,
                "input_spec": inp,
                "num_qubits": prog.num_qubits,
                "num_clbits": prog.num_clbits,
                "oracle_passed": oracle_res.passed,
                "baseline_tvd": oracle_res.tvd,
                "total_mutants": camp.summary.total_mutants,
                "killed_mutants": camp.summary.killed_mutants,
                "survived_mutants": camp.summary.survived_mutants,
                "equivalent_mutants": camp.summary.equivalent_mutants,
                "mutation_score": camp.summary.mutation_score,
            }
        )

    student_df = pd.DataFrame(student_rows)
    export_dataframe_csv(student_df, "results/student_programs_results.csv")

    # Save Bugs4Q reproduction summary figure
    fig_path = resolve_path("results/figures/bugs4q_reproduction_summary.png")
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    counts = b4q_df["reproduction_status"].value_counts()
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    cats = ["REPRODUCED", "NOT_REPRODUCED", "COMPATIBILITY_ERROR"]
    vals = [int(counts.get(c, 0)) for c in cats]
    bars = ax.bar(cats, vals, color=["#2ca02c", "#ff7f0e", "#d62728"])
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.15, str(v), ha="center")
    ax.set_ylabel("Number of Bugs4Q Cases")
    ax.set_title("Bugs4Q Real-Bug Reproduction & Compatibility Outcomes (n=20)")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(fig_path, dpi=150)
    plt.close(fig)

    create_manifest(
        experiment_type="benchmark",
        random_seed=eff_seed,
        parameters={"mode": eff_mode, "shots": shots, "num_mutants": num_mutants},
        artifacts=["results/bugs4q_results.csv", "results/student_programs_results.csv", str(fig_path)],
    ).save()

    logger.info("Bugs4Q status counts: %s", dict(counts))
    return b4q_df, student_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Bugs4Q & Student Program Benchmarks")
    parser.add_argument("--mode", choices=["quick", "full"], default="quick")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_benchmark_experiment(mode=args.mode, seed=args.seed)


if __name__ == "__main__":
    main()
