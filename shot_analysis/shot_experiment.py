"""Shot budget experimental framework with repeated trials and noise awareness."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

import pandas as pd

from analysis.metrics import (
    compute_classification_metrics,
    mean_confidence_interval,
    shot_efficiency,
)
from circuits.circuit_loader import load_circuit
from config_loader import get_logger, load_config
from mutation_testing.mutant_generator import Mutant, MutantGenerator
from mutation_testing.mutation_analyzer import verify_behavioral_equivalence
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle

logger = get_logger(__name__)


@dataclass
class ShotBudgetResult:
    """Aggregated statistical metrics for a single tested shot budget."""

    circuit_name: str
    noise_model: str
    noise_probability: float
    shots: int
    trials: int
    total_evaluations: int
    tp: int
    tn: int
    fp: int
    fn: int
    detection_accuracy: float
    accuracy_ci_low: float
    accuracy_ci_high: float
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    false_negative_rate: float
    mean_execution_time_s: float
    time_ci_low: float
    time_ci_high: float
    mean_tvd: float
    tvd_ci_low: float
    tvd_ci_high: float
    shot_efficiency: float
    seed: int
    detection_rate: float = 0.0
    detection_ci_low: float = 0.0
    detection_ci_high: float = 0.0
    fpr_ci_low: float = 0.0
    fpr_ci_high: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Convert result to dictionary."""
        return asdict(self)


def run_shot_budget_experiment(
    circuit_name: str = "bell_state",
    shot_budgets: Sequence[int] | None = None,
    operators: Sequence[str] | None = None,
    num_mutants: int | None = None,
    trials: int | None = None,
    noise_model: str = "ideal",
    noise_probability: float = 0.0,
    alpha: float | None = None,
    seed: int | None = None,
    circuit_kwargs: dict[str, Any] | None = None,
    mutants: Sequence[Mutant] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evaluate mutation detection reliability across shot budgets and repeated trials.

    Returns:
        summary_df: One row per shot budget with accuracy, FPR, FNR, CIs, and runtime.
        detail_df: Trial-level evaluation records for every mutant and control execution.
    """
    cfg = load_config()
    mode = cfg.get("project", {}).get("mode", "quick")
    default_seed = int(seed if seed is not None else cfg.get("project", {}).get("random_seed", 42))
    sim_cfg = cfg.get("simulation", {})
    shot_cfg = cfg.get("shot_analysis", {})

    if shot_budgets is None:
        key = "quick_shot_budgets" if mode == "quick" else "available_shot_budgets"
        budgets = [int(s) for s in sim_cfg.get(key, [100, 500, 1000, 2000, 5000, 10000])]
    else:
        budgets = [int(s) for s in shot_budgets]

    for s in budgets:
        if s <= 0:
            raise ValueError(f"All shot budgets must be positive, got {s}.")
    budgets = sorted(set(budgets))

    n_trials = int(
        trials
        if trials is not None
        else (shot_cfg.get("quick_trials", 5) if mode == "quick" else shot_cfg.get("full_trials", 20))
    )
    if n_trials <= 0:
        raise ValueError(f"trials must be positive, got {n_trials}.")

    conf_level = float(shot_cfg.get("confidence_level", 0.95))
    oracle = QuantumTestOracle(alpha=alpha, seed=default_seed)
    orig_circuit = load_circuit(circuit_name, **(circuit_kwargs or {}))

    if mutants is None:
        generator = MutantGenerator(seed=default_seed)
        mutant_list = generator.generate_mutants(
            original_circuit=orig_circuit,
            operators=operators,
            num_mutants=num_mutants,
            seed=default_seed,
        )
    else:
        mutant_list = list(mutants)

    valid_mutants = [m for m in mutant_list if m.record.is_valid]

    # Establish true behavioral equivalence under ideal noiseless model once per mutant
    truth_map: dict[str, bool] = {}
    for idx, mutant in enumerate(valid_mutants):
        is_eq, _ = verify_behavioral_equivalence(
            orig_circuit, mutant.circuit, seed=default_seed + idx
        )
        truth_map[mutant.mutant_id] = is_eq

    summary_rows: list[dict[str, Any]] = []
    detail_rows: list[dict[str, Any]] = []

    for shots in budgets:
        tp = tn = fp = fn = 0
        exec_times: list[float] = []
        tvds: list[float] = []

        for trial in range(n_trials):
            trial_seed = default_seed + trial * 1009 + shots
            orig_sim = run_simulation(
                orig_circuit,
                shots=shots,
                noise_model=noise_model,
                noise_probability=noise_probability,
                seed=trial_seed,
            )

            # Negative control: independent execution of the unmodified original circuit
            ctrl_sim = run_simulation(
                orig_circuit,
                shots=shots,
                noise_model=noise_model,
                noise_probability=noise_probability,
                seed=trial_seed + 50000,
            )
            ctrl_oracle = oracle.compare_executions(
                orig_sim.counts, ctrl_sim.counts, seed=trial_seed + 50000
            )
            exec_times.append(ctrl_sim.execution_time_s)
            tvds.append(ctrl_oracle.tvd)

            if ctrl_oracle.passed:
                tn += 1
                ctrl_outcome = "TN"
            else:
                fp += 1
                ctrl_outcome = "FP"

            detail_rows.append(
                {
                    "circuit_name": circuit_name,
                    "shots": shots,
                    "trial": trial,
                    "noise_model": noise_model,
                    "noise_probability": float(noise_probability),
                    "mutant_id": "CONTROL_UNMUTATED",
                    "operator": "control",
                    "ground_truth_faulty": False,
                    "predicted_faulty": not ctrl_oracle.passed,
                    "outcome": ctrl_outcome,
                    "tvd": ctrl_oracle.tvd,
                    "p_value": ctrl_oracle.p_value,
                    "execution_time_s": ctrl_sim.execution_time_s,
                    "seed": trial_seed + 50000,
                }
            )

            for m_idx, mutant in enumerate(valid_mutants):
                mut_seed = trial_seed + (m_idx + 1) * 31
                mut_sim = run_simulation(
                    mutant.circuit,
                    shots=shots,
                    noise_model=noise_model,
                    noise_probability=noise_probability,
                    seed=mut_seed,
                )
                mut_oracle = oracle.compare_executions(
                    orig_sim.counts, mut_sim.counts, seed=mut_seed
                )
                exec_times.append(mut_sim.execution_time_s)
                tvds.append(mut_oracle.tvd)

                is_equiv = truth_map[mutant.mutant_id]
                is_faulty = not is_equiv
                predicted_faulty = not mut_oracle.passed

                if is_faulty and predicted_faulty:
                    tp += 1
                    outcome = "TP"
                elif is_faulty and not predicted_faulty:
                    fn += 1
                    outcome = "FN"
                elif not is_faulty and predicted_faulty:
                    fp += 1
                    outcome = "FP"
                else:
                    tn += 1
                    outcome = "TN"

                detail_rows.append(
                    {
                        "circuit_name": circuit_name,
                        "shots": shots,
                        "trial": trial,
                        "noise_model": noise_model,
                        "noise_probability": float(noise_probability),
                        "mutant_id": mutant.mutant_id,
                        "operator": mutant.record.operator,
                        "ground_truth_faulty": is_faulty,
                        "predicted_faulty": predicted_faulty,
                        "outcome": outcome,
                        "tvd": mut_oracle.tvd,
                        "p_value": mut_oracle.p_value,
                        "execution_time_s": mut_sim.execution_time_s,
                        "seed": mut_seed,
                    }
                )

        cls_metrics = compute_classification_metrics(
            tp=tp, tn=tn, fp=fp, fn=fn, confidence=conf_level
        )
        mean_time, time_low, time_high = mean_confidence_interval(
            exec_times, confidence=conf_level
        )
        mean_tvd, tvd_low, tvd_high = mean_confidence_interval(tvds, confidence=conf_level)

        summary_rows.append(
            ShotBudgetResult(
                circuit_name=circuit_name,
                noise_model=noise_model,
                noise_probability=float(noise_probability),
                shots=shots,
                trials=n_trials,
                total_evaluations=tp + tn + fp + fn,
                tp=tp,
                tn=tn,
                fp=fp,
                fn=fn,
                detection_accuracy=cls_metrics.accuracy,
                accuracy_ci_low=cls_metrics.accuracy_ci_low,
                accuracy_ci_high=cls_metrics.accuracy_ci_high,
                precision=cls_metrics.precision,
                recall=cls_metrics.recall,
                f1_score=cls_metrics.f1_score,
                false_positive_rate=cls_metrics.false_positive_rate,
                false_negative_rate=cls_metrics.false_negative_rate,
                mean_execution_time_s=mean_time,
                time_ci_low=time_low,
                time_ci_high=time_high,
                mean_tvd=mean_tvd,
                tvd_ci_low=tvd_low,
                tvd_ci_high=tvd_high,
                shot_efficiency=shot_efficiency(cls_metrics.accuracy, shots),
                seed=default_seed,
                detection_rate=cls_metrics.recall,
                detection_ci_low=cls_metrics.recall_ci_low,
                detection_ci_high=cls_metrics.recall_ci_high,
                fpr_ci_low=cls_metrics.fpr_ci_low,
                fpr_ci_high=cls_metrics.fpr_ci_high,
            ).to_dict()
        )

    return pd.DataFrame(summary_rows), pd.DataFrame(detail_rows)
