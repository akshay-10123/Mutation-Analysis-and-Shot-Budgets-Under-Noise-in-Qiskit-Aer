"""Tests for statistical metrics, oracle decisions, SQLite DB, and exports."""

import pytest

from analysis.metrics import (
    compute_classification_metrics,
    mutation_score,
    shot_efficiency,
    total_variation_distance,
    wilson_confidence_interval,
)
from analysis.report_generator import export_dataframe_csv, generate_markdown_report
from analysis.statistical_tests import apply_multiple_testing_correction
from database.db_manager import DatabaseManager, DuplicateExperimentError
from test_generation.test_oracle import QuantumTestOracle


def test_statistical_metric_calculations():
    p = {"00": 0.5, "11": 0.5, "01": 0.0, "10": 0.0}
    q = {"00": 0.25, "11": 0.25, "01": 0.25, "10": 0.25}
    assert total_variation_distance(p, q) == pytest.approx(0.5)
    assert total_variation_distance(p, p) == pytest.approx(0.0)

    assert mutation_score(killed=8, valid=10, confirmed_equivalent=2) == pytest.approx(100.0)
    assert shot_efficiency(0.95, 1000) == pytest.approx(0.95)

    cm = compute_classification_metrics(tp=8, tn=9, fp=1, fn=2)
    assert cm.accuracy == pytest.approx(17 / 20)
    assert cm.precision == pytest.approx(8 / 9)
    assert cm.recall == pytest.approx(8 / 10)
    assert cm.false_positive_rate == pytest.approx(1 / 10)
    assert cm.false_negative_rate == pytest.approx(2 / 10)
    assert 0.0 <= cm.accuracy_ci_low <= cm.accuracy <= cm.accuracy_ci_high <= 1.0

    low, high = wilson_confidence_interval(0, 0)
    assert (low, high) == (0.0, 0.0)


def test_oracle_handles_sparse_and_forbidden_outcomes():
    oracle = QuantumTestOracle(alpha=0.05, monte_carlo_samples=500, seed=42)
    exp = {"000": 0.5, "111": 0.5}
    # Forbidden outcome hit -> immediate FAIL
    bad_res = oracle.evaluate_against_expected({"000": 50, "111": 49, "010": 1}, exp, seed=42)
    assert not bad_res.passed
    assert bad_res.test_name == "forbidden_outcome_check"

    # Sparse valid counts -> falls back cleanly
    sparse_exp = {f"{i:03b}": 1 / 8 for i in range(8)}
    sparse_obs = {f"{i:03b}": 3 for i in range(8)}  # 24 shots, E_i=3 < 5 -> Monte Carlo
    mc_res = oracle.evaluate_against_expected(sparse_obs, sparse_exp, seed=42)
    assert mc_res.test_name == "monte_carlo_multinomial"
    assert mc_res.passed


def test_database_crud_deduplication_and_export(tmp_path):
    db_file = tmp_path / "test_exp.db"
    db = DatabaseManager(db_path=db_file)

    record = {
        "experiment_id": "EXP_TEST_001",
        "experiment_type": "mutation",
        "circuit_name": "bell_state",
        "mutation_type": "gate_deletion",
        "mutant_id": "M_001",
        "shot_count": 1000,
        "noise_model": "ideal",
        "noise_probability": 0.0,
        "random_seed": 42,
        "test_outcome": "FAIL",
        "mutation_classification": "KILLED",
        "mutation_score": 100.0,
        "detection_accuracy": 1.0,
        "execution_time": 0.05,
        "statistical_results": {"tvd": 0.5, "p_value": 0.0},
    }

    eid = db.save_experiment(record)
    assert eid == "EXP_TEST_001"

    # Duplicate ID raises DuplicateExperimentError by default
    with pytest.raises(DuplicateExperimentError):
        db.save_experiment(record, on_duplicate="raise")

    # Skip mode returns existing ID cleanly
    assert db.save_experiment(record, on_duplicate="skip") == "EXP_TEST_001"

    fetched = db.get_experiment("EXP_TEST_001")
    assert fetched is not None
    assert fetched["statistical_results"]["tvd"] == 0.5

    df = db.list_experiments()
    assert len(df) == 1

    csv_out = tmp_path / "exported.csv"
    db.export_history_csv(csv_out)
    assert csv_out.exists()

    df_out = tmp_path / "df_export.csv"
    export_dataframe_csv(df, df_out)
    assert df_out.exists()

    md = generate_markdown_report(shot_df=None, output_path=tmp_path / "report.md")
    assert "Quantum Mutation Testing" in md
    assert (tmp_path / "report.md").exists()


def test_multiple_testing_correction_methods_and_oracle_batch():
    raw_p = [0.005, 0.02, 0.04, 0.50]

    bonf = apply_multiple_testing_correction(raw_p, method="bonferroni", alpha=0.05)
    assert bonf.adjusted_p_values == pytest.approx([0.02, 0.08, 0.16, 1.0])
    assert bonf.rejected == [True, False, False, False]

    holm = apply_multiple_testing_correction(raw_p, method="holm", alpha=0.05)
    assert holm.adjusted_p_values == pytest.approx([0.02, 0.06, 0.08, 0.50])
    assert holm.rejected == [True, False, False, False]

    bh = apply_multiple_testing_correction(raw_p, method="benjamini-hochberg", alpha=0.05)
    assert bh.adjusted_p_values == pytest.approx([0.02, 0.04, 0.05333333, 0.50], rel=1e-4)
    assert bh.rejected == [True, True, False, False]

    oracle = QuantumTestOracle(alpha=0.05, seed=42)
    exp = {"00": 0.5, "11": 0.5}
    r1 = oracle.evaluate_against_expected({"00": 490, "11": 510}, exp, seed=1)
    r2 = oracle.evaluate_against_expected({"00": 100, "11": 900}, exp, seed=2)
    assert r1.hypothesis_type == "goodness_of_fit"
    corrected = oracle.apply_batch_correction([r1, r2], method="holm")
    assert corrected[0].correction_method == "holm"
    assert corrected[0].passed is True
    assert corrected[1].passed is False
