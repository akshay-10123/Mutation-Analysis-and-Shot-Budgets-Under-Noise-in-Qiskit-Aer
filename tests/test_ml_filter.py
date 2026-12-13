"""Tests for ML noise vs. fault dataset generation, group splitting, and evaluation."""

from ml_noise_filter.dataset_generator import generate_ml_dataset
from ml_noise_filter.feature_extractor import FEATURE_COLUMNS
from ml_noise_filter.model_evaluator import evaluate_ml_vs_oracle
from ml_noise_filter.model_trainer import split_dataset_by_group, train_models
from ml_noise_filter.noise_filter import MLNoiseFilter
from circuits.circuit_loader import load_circuit
from simulation.simulation_runner import run_simulation


def test_ml_dataset_four_regimes_and_no_group_leakage():
    df = generate_ml_dataset(
        circuits=["bell_state"],
        shot_budgets=[250, 500],
        noise_configs=[("depolarizing", 0.05), ("readout_error", 0.05)],
        mutants_per_circuit=6,
        control_repeats=4,
        seed=42,
    )
    assert set(df["regime"]) == {"clean", "noisy_clean", "faulty_ideal", "faulty_noisy"}
    assert set(df["is_faulty"]) == {0, 1}
    assert set(df["is_noisy"]) == {0, 1}
    assert all(col in df.columns for col in FEATURE_COLUMNS)

    tr, te = split_dataset_by_group(df, test_size=0.30, seed=42)
    assert (set(tr["group_id"]) & set(te["group_id"])) == set()


def test_ml_training_evaluation_and_transparent_filter():
    df = generate_ml_dataset(
        circuits=["bell_state", "ghz_state"],
        shot_budgets=[250, 500],
        noise_configs=[("depolarizing", 0.05)],
        mutants_per_circuit=6,
        control_repeats=4,
        seed=42,
    )
    bundles = train_models(df, test_size=0.30, seed=42)
    assert set(bundles.keys()) == {"logistic_regression", "random_forest", "gradient_boosting"}

    eval_df = evaluate_ml_vs_oracle(bundles)
    assert "Statistical_Oracle_Baseline" in set(eval_df["method"])
    assert "ML_random_forest" in set(eval_df["method"])

    flt = MLNoiseFilter(bundles["random_forest"])
    bell = load_circuit("bell_state")
    r_sim = run_simulation(bell, shots=500, noise_model="ideal", seed=42)
    c_sim = run_simulation(bell, shots=500, noise_model="depolarizing", noise_probability=0.05, seed=99)
    decision = flt.evaluate_execution(r_sim.counts, c_sim.counts, bell, bell, seed=99)
    assert decision.suppressed_without_review is False
    assert 0.0 <= decision.ml_fault_probability <= 1.0
    assert 0.0 <= decision.ml_noise_probability <= 1.0
