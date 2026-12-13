"""Executable mutation testing experiment across circuits and operators."""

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
from circuits.circuit_loader import SUPPORTED_CIRCUITS, get_expected_distribution, load_circuit
from config_loader import get_logger, load_config
from database.db_manager import DatabaseManager
from mutation_testing.mutation_engine import MutationEngine
from visualization.mutation_plots import (
    save_killed_vs_survived_plot,
    save_mutation_score_by_operator_plot,
    save_original_vs_mutated_plot,
)

logger = get_logger("run_mutation_experiment")


def run_mutation_experiment(
    circuits: Sequence[str] | None = None,
    mode: str | None = None,
    shots: int | None = None,
    seed: int | None = None,
) -> pd.DataFrame:
    """Execute mutation testing campaigns across circuits and persist CSV/DB/figures."""
    cfg = load_config()
    eff_mode = mode or cfg["project"].get("mode", "quick")
    eff_seed = int(seed if seed is not None else cfg["project"].get("random_seed", 42))
    eff_shots = int(shots if shots is not None else cfg["simulation"].get("default_shots", 1000))
    num_mutants = int(
        cfg["mutation_testing"].get(
            "quick_mutants_per_circuit" if eff_mode == "quick" else "full_mutants_per_circuit",
            12,
        )
    )
    target_circuits = list(circuits) if circuits else list(SUPPORTED_CIRCUITS)
    operators = cfg["mutation_testing"].get("operators")
    tele_basis = str(cfg["mutation_testing"].get("teleportation_mutation_basis", "X"))
    alpha = float(cfg["test_oracle"].get("significance_level", 0.05))

    engine = MutationEngine(seed=eff_seed)
    db = DatabaseManager()
    all_rows: list[dict] = []
    sample_dist_pair = None

    for c_idx, cname in enumerate(target_circuits):
        try:
            logger.info("Running mutation campaign for %s (mode=%s, mutants=%d, shots=%d, seed=%d)", cname, eff_mode, num_mutants, eff_shots, eff_seed)
            c_kwargs = {"measurement_basis": tele_basis} if cname == "quantum_teleportation" else {}
            qc = load_circuit(cname, **c_kwargs)
            exp_dist = get_expected_distribution(cname, **c_kwargs)
            campaign = engine.run_campaign(
                original_circuit=qc,
                operators=operators,
                num_mutants=num_mutants,
                shots=eff_shots,
                noise_model="ideal",
                noise_probability=0.0,
                alpha=alpha,
                seed=eff_seed + c_idx * 100,
                check_equivalence=True,
                expected_distribution=exp_dist,
            )
            logger.info(
                "%s summary: total=%d, valid=%d, killed=%d, survived=%d, equiv=%d, score=%.2f%%",
                cname,
                campaign.summary.total_mutants,
                campaign.summary.valid_mutants,
                campaign.summary.killed_mutants,
                campaign.summary.survived_mutants,
                campaign.summary.equivalent_mutants,
                campaign.summary.mutation_score,
            )

            db_records = []
            for ev in campaign.evaluations:
                row = ev.to_dict()
                row["mutation_score"] = campaign.summary.mutation_score
                row["seed"] = eff_seed + c_idx * 100
                all_rows.append(
                    {
                        k: v
                        for k, v in row.items()
                        if k not in ("original_probabilities", "mutant_probabilities")
                    }
                )
                if sample_dist_pair is None and ev.classification == "KILLED":
                    sample_dist_pair = (
                        ev.original_probabilities,
                        ev.mutant_probabilities,
                        f"{cname}: Original vs. {ev.mutant_id} ({ev.operator})",
                    )
                db_records.append(
                    {
                        "experiment_id": f"MUT_{cname}_{ev.mutant_id}_{eff_shots}_ideal_{eff_seed}",
                        "experiment_type": "mutation",
                        "circuit_name": cname,
                        "mutation_type": ev.operator,
                        "mutant_id": ev.mutant_id,
                        "shot_count": eff_shots,
                        "noise_model": "ideal",
                        "noise_probability": 0.0,
                        "random_seed": eff_seed + c_idx * 100,
                        "test_outcome": "FAIL" if ev.classification == "KILLED" else "PASS",
                        "mutation_classification": ev.classification,
                        "mutation_score": campaign.summary.mutation_score,
                        "detection_accuracy": 0.0,
                        "execution_time": ev.execution_time_s,
                        "statistical_results": {
                            "tvd": ev.tvd,
                            "p_value": ev.p_value,
                            "test_name": ev.test_name,
                            "equivalence_method": ev.equivalence_method,
                        },
                    }
                )
            db.save_experiments_batch(db_records, on_duplicate="skip")
        except Exception as exc:
            logger.error("Mutation experiment failed for circuit %s: %s", cname, exc, exc_info=True)

    df = pd.DataFrame(all_rows)
    if not df.empty:
        csv_path = export_dataframe_csv(df, cfg["storage"]["mutation_csv"])
        fig_dir = Path(cfg["storage"]["figures_dir"])
        save_mutation_score_by_operator_plot(df, fig_dir / "mutation_score_by_operator.png")
        save_killed_vs_survived_plot(df, fig_dir / "killed_vs_survived.png")
        if sample_dist_pair is not None:
            save_original_vs_mutated_plot(
                sample_dist_pair[0],
                sample_dist_pair[1],
                fig_dir / "original_vs_mutated_dist.png",
                title=sample_dist_pair[2],
            )
        logger.info("Saved mutation CSV to %s and figures to %s", csv_path, fig_dir)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Quantum Mutation Testing Experiment")
    parser.add_argument("--mode", choices=["quick", "full"], default=None)
    parser.add_argument("--circuit", type=str, default=None, help="Specific circuit name or omit for all")
    parser.add_argument("--shots", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    circuits = [args.circuit] if args.circuit else None
    run_mutation_experiment(circuits=circuits, mode=args.mode, shots=args.shots, seed=args.seed)


if __name__ == "__main__":
    main()
