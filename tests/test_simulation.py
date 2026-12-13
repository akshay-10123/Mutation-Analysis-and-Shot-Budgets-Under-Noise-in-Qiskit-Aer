"""Tests for Qiskit Aer ideal/noisy simulation, noise models, and shot budget sweeps."""

import pandas as pd
import pytest
from qiskit import QuantumCircuit

from circuits.circuit_loader import load_circuit
from shot_analysis.shot_experiment import run_shot_budget_experiment
from shot_analysis.shot_optimizer import optimize_shot_budget
from simulation.noise_models import SUPPORTED_NOISE_MODELS, build_noise_model
from simulation.simulation_runner import run_simulation


def test_noise_model_creation_and_invalid_inputs():
    for nm in SUPPORTED_NOISE_MODELS:
        model = build_noise_model(nm, 0.05)
        if nm == "ideal":
            assert model is None
        else:
            assert model is not None

    with pytest.raises(ValueError):
        build_noise_model("depolarizing", -0.01)
    with pytest.raises(ValueError):
        build_noise_model("amplitude_damping", 1.2)
    with pytest.raises(ValueError):
        build_noise_model("unknown_noise", 0.01)


@pytest.mark.parametrize("noise_model", ["depolarizing", "amplitude_damping", "phase_damping", "readout_error"])
def test_noisy_simulation_runs_all_four_models(noise_model):
    bell = load_circuit("bell_state")
    res = run_simulation(
        bell,
        shots=500,
        noise_model=noise_model,
        noise_probability=0.05,
        seed=42,
    )
    assert res.shots == 500
    assert sum(res.counts.values()) == 500
    assert res.noise_model == noise_model
    assert res.noise_probability == pytest.approx(0.05)
    assert sum(res.probabilities.values()) == pytest.approx(1.0)


def test_simulation_edge_cases_zero_shots_and_invalid_circuit():
    bell = load_circuit("bell_state")
    with pytest.raises(ValueError):
        run_simulation(bell, shots=0)
    with pytest.raises(ValueError):
        run_simulation(bell, shots=-50)

    unmeasured = QuantumCircuit(2, 2)
    unmeasured.h(0)
    with pytest.raises(ValueError):
        run_simulation(unmeasured, shots=100)


def test_shot_budget_execution_and_optimizer():
    summary_df, detail_df = run_shot_budget_experiment(
        circuit_name="bell_state",
        shot_budgets=[100, 500],
        operators=["gate_deletion", "gate_replacement"],
        num_mutants=3,
        trials=2,
        noise_model="ideal",
        seed=42,
    )
    assert len(summary_df) == 2
    assert set(summary_df["shots"]) == {100, 500}
    assert not detail_df.empty
    assert all(0.0 <= v <= 1.0 for v in summary_df["detection_accuracy"])

    opt = optimize_shot_budget(summary_df, target_reliability=0.75, max_false_alarm_rate=0.20)
    assert opt.target_reliability == pytest.approx(0.75)
    if opt.target_met:
        assert opt.optimal_shots in (100, 500)


def test_dual_threshold_and_ci_bound_shot_optimizer():
    df = pd.DataFrame(
        [
            {
                "shots": 100,
                "detection_accuracy": 0.85,
                "accuracy_ci_low": 0.78,
                "accuracy_ci_high": 0.90,
                "detection_rate": 0.86,
                "detection_ci_low": 0.78,
                "detection_ci_high": 0.92,
                "false_positive_rate": 0.08,
                "fpr_ci_low": 0.04,
                "fpr_ci_high": 0.14,
                "mean_execution_time_s": 0.01,
            },
            {
                "shots": 1000,
                "detection_accuracy": 0.94,
                "accuracy_ci_low": 0.88,
                "accuracy_ci_high": 0.97,
                "detection_rate": 0.95,
                "detection_ci_low": 0.89,
                "detection_ci_high": 0.98,
                "false_positive_rate": 0.03,
                "fpr_ci_low": 0.01,
                "fpr_ci_high": 0.07,
                "mean_execution_time_s": 0.02,
            },
            {
                "shots": 5000,
                "detection_accuracy": 0.97,
                "accuracy_ci_low": 0.94,
                "accuracy_ci_high": 0.99,
                "detection_rate": 0.98,
                "detection_ci_low": 0.94,
                "detection_ci_high": 0.99,
                "false_positive_rate": 0.02,
                "fpr_ci_low": 0.01,
                "fpr_ci_high": 0.04,
                "mean_execution_time_s": 0.03,
            },
        ]
    )
    # Point estimate satisfied at 1000
    opt_pt = optimize_shot_budget(df, target_reliability=0.90, max_false_alarm_rate=0.05, require_ci_bounds=False)
    assert opt_pt.target_met is True
    assert opt_pt.optimal_shots == 1000

    # Strict 95% CI bounds require 5000 (since at 1000: det_ci_low=0.89<0.90 and fpr_ci_high=0.07>0.05)
    opt_ci = optimize_shot_budget(df, target_reliability=0.90, max_false_alarm_rate=0.05, require_ci_bounds=True)
    assert opt_ci.target_met is True
    assert opt_ci.optimal_shots == 5000

    # Impossible target must honestly report target_met=False
    opt_fail = optimize_shot_budget(df, target_reliability=0.995, max_false_alarm_rate=0.005, require_ci_bounds=True)
    assert opt_fail.target_met is False
    assert opt_fail.optimal_shots is None
