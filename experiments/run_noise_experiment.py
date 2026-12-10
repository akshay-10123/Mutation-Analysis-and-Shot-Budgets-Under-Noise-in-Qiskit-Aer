"""Executable noise sensitivity experiment across noise models, levels, and shots."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.metrics import compute_classification_metrics, mutation_score as calc_mutation_score
from analysis.report_generator import export_dataframe_csv
from circuits.circuit_loader import SUPPORTED_CIRCUITS, load_circuit
from config_loader import get_logger, load_config
from database.db_manager import DatabaseManager
from mutation_testing.mutant_generator import MutantGenerator
from mutation_testing.mutation_analyzer import analyze_mutants, verify_behavioral_equivalence
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle
from visualization.noise_plots import (
    save_accuracy_vs_shots_by_noise_plot,
    save_ideal_vs_noisy_distribution_plot,
    save_noise_model_comparison_plot,
    save_noise_probability_vs_mutation_score_plot,
)

logger = get_logger("run_noise_experiment")


def run_noise_experiment(
    circuits: Sequence[str] | None = None,
    mode: str | None = None,
    seed: int | None = None,
) -> pd.DataFrame:
    """Execute noise model and probability sweeps across circuits and shot budgets."""
    cfg = load_config()
    eff_mode = mode or cfg["project"].get("mode", "quick")
    eff_seed = int(seed if seed is not None else cfg["project"].get("random_seed", 42))
    noise_models = list(cfg["simulation"].get("noise_models", ["depolarizing", "amplitude_damping", "phase_damping", "readout_error"]))
    noise_probs = (
        [0.001, 0.01, 0.05, 0.10]
        if eff_mode == "full"
        else [0.001, 0.01, 0.05, 0.10]
    )
    shot_budgets = (
        [500, 1000, 2000]
        if eff_mode == "quick"
        else list(cfg["simulation"].get("available_shot_budgets", [100, 500, 1000, 2000, 5000, 10000]))
    )
    num_mutants = int(
        cfg["mutation_testing"].get(
            "quick_mutants_per_circuit" if eff_mode == "quick" else "full_mutants_per_circuit",
            12,
        )
    )
    target_circuits = list(circuits) if circuits else list(SUPPORTED_CIRCUITS)
    alpha = float(cfg["test_oracle"].get("significance_level", 0.05))

    db = DatabaseManager()
    oracle = QuantumTestOracle(alpha=alpha, seed=eff_seed)
    generator = MutantGenerator(seed=eff_seed)
    rows: list[dict] = []
    ideal_noisy_sample = None

    for c_idx, cname in enumerate(target_circuits):
        try:
            orig_qc = load_circuit(cname)
            mutants = generator.generate_mutants(
                orig_qc, num_mutants=num_mutants, seed=eff_seed + c_idx * 100
            )
            valid_mutants = [m for m in mutants if m.record.is_valid]
            truth_eq = {
                m.mutant_id: verify_behavioral_equivalence(
                    orig_qc, m.circuit, seed=eff_seed + c_idx * 100 + i
                )[0]
                for i, m in enumerate(valid_mutants)
            }

            if ideal_noisy_sample is None:
                id_sim = run_simulation(orig_qc, shots=2000, noise_model="ideal", seed=eff_seed)
                ns_sim = run_simulation(
                    orig_qc, shots=2000, noise_model="depolarizing", noise_probability=0.10, seed=eff_seed
                )
                ideal_noisy_sample = (
                    id_sim.probabilities,
                    ns_sim.probabilities,
                    f"{cname}: Ideal vs. Depolarizing (p=0.10, shots=2000)",
                )

            for nm in noise_models:
                for prob in noise_probs:
                    for shots in shot_budgets:
                        evals, summary = analyze_mutants(
                            original_circuit=orig_qc,
                            mutants=valid_mutants,
                            shots=int(shots),
                            noise_model=nm,
                            noise_probability=float(prob),
                            alpha=alpha,
                            seed=eff_seed + c_idx * 100,
                            check_equivalence=False,
                        )
                        tp = tn = fp = fn = 0
                        for ev in evals:
                            is_faulty = not truth_eq[ev.mutant_id]
                            pred_faulty = ev.classification == "KILLED"
                            if is_faulty and pred_faulty:
                                tp += 1
                            elif is_faulty and not pred_faulty:
                                fn += 1
                            elif not is_faulty and pred_faulty:
                                fp += 1
                            else:
                                tn += 1

                        # Negative control for FPR
                        orig_a = run_simulation(orig_qc, shots=int(shots), noise_model=nm, noise_probability=float(prob), seed=eff_seed)
                        orig_b = run_simulation(orig_qc, shots=int(shots), noise_model=nm, noise_probability=float(prob), seed=eff_seed + 9999)
                        ctrl_res = oracle.compare_executions(orig_a.counts, orig_b.counts, seed=eff_seed + 9999)
                        if ctrl_res.passed:
                            tn += 1
                        else:
                            fp += 1

                        cm = compute_classification_metrics(tp=tp, tn=tn, fp=fp, fn=fn)
                        mean_tvd = sum(e.tvd for e in evals) / len(evals) if evals else 0.0
                        equiv_count = sum(1 for v in truth_eq.values() if v)
                        adj_mut_score = calc_mutation_score(
                            killed=tp,
                            valid=len(valid_mutants),
                            confirmed_equivalent=equiv_count,
                        )
                        row = {
                            "circuit_name": cname,
                            "noise_model": nm,
                            "noise_probability": float(prob),
                            "shots": int(shots),
                            "total_mutants": summary.total_mutants,
                            "killed_mutants": tp,
                            "survived_mutants": fn,
                            "equivalent_mutants": equiv_count,
                            "mutation_score": adj_mut_score,
                            "detection_accuracy": cm.accuracy,
                            "false_positive_rate": cm.false_positive_rate,
                            "false_negative_rate": cm.false_negative_rate,
                            "mean_tvd": mean_tvd,
                            "seed": eff_seed + c_idx * 100,
                        }
                        rows.append(row)
                        db.save_experiment(
                            {
                                "experiment_id": f"NOISE_{cname}_{nm}_{prob}_{shots}_{eff_seed}_v2",
                                "experiment_type": "noise_analysis",
                                "circuit_name": cname,
                                "mutation_type": "all_operators",
                                "mutant_id": f"SET_{len(valid_mutants)}",
                                "shot_count": int(shots),
                                "noise_model": nm,
                                "noise_probability": float(prob),
                                "random_seed": eff_seed + c_idx * 100,
                                "test_outcome": "COMPLETED",
                                "mutation_classification": "AGGREGATE",
                                "mutation_score": adj_mut_score,
                                "detection_accuracy": cm.accuracy,
                                "execution_time": sum(e.execution_time_s for e in evals),
                                "statistical_results": row,
                            },
                            on_duplicate="skip",
                        )
            logger.info("Completed noise sweep for %s", cname)
        except Exception as exc:
            logger.error("Noise experiment failed for %s: %s", cname, exc, exc_info=True)

    df = pd.DataFrame(rows)
    if not df.empty:
        csv_path = export_dataframe_csv(df, cfg["storage"]["noise_csv"])
        fig_dir = Path(cfg["storage"]["figures_dir"])
        save_noise_probability_vs_mutation_score_plot(
            df, fig_dir / "noise_prob_vs_mutation_score.png"
        )
        save_noise_model_comparison_plot(df, fig_dir / "noise_model_comparison.png")
        save_accuracy_vs_shots_by_noise_plot(df, fig_dir / "accuracy_vs_shots_by_noise.png")
        if ideal_noisy_sample is not None:
            save_ideal_vs_noisy_distribution_plot(
                ideal_noisy_sample[0],
                ideal_noisy_sample[1],
                fig_dir / "ideal_vs_noisy_dist.png",
                title=ideal_noisy_sample[2],
            )
        logger.info("Saved noise CSV to %s and figures to %s", csv_path, fig_dir)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Quantum Noise Sensitivity Experiment")
    parser.add_argument("--mode", choices=["quick", "full"], default=None)
    parser.add_argument("--circuit", type=str, default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    circuits = [args.circuit] if args.circuit else None
    run_noise_experiment(circuits=circuits, mode=args.mode, seed=args.seed)


if __name__ == "__main__":
    main()
