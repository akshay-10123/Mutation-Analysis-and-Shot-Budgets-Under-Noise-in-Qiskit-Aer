"""Tests for reproducibility management, manifests, seeds, and environment reports."""

from reproducibility.environment_manager import HistoricalEnvManager, capture_environment_info
from reproducibility.environment_report import build_environment_report
from reproducibility.experiment_manifest import create_manifest
from reproducibility.random_seed_manager import derive_seed, set_global_seeds


def test_seed_derivation_and_manifest_creation(tmp_path):
    s1 = derive_seed(42, "bell_state", 1000)
    s2 = derive_seed(42, "bell_state", 1000)
    s3 = derive_seed(42, "ghz_state", 1000)
    assert s1 == s2
    assert s1 != s3
    assert set_global_seeds(42) == 42

    env = capture_environment_info()
    assert "qiskit" in env["packages"]
    assert "scikit-learn" in env["packages"]

    man = create_manifest(
        experiment_type="unit_test",
        random_seed=42,
        parameters={"shots": 1000},
        bug_id="B4Q_01_14635",
    )
    saved = man.save(output_dir=tmp_path)
    assert saved.exists()


def test_environment_report_and_historical_lookup():
    rep = build_environment_report()
    assert "Primary Environment Packages" in rep["markdown"]
    mgr = HistoricalEnvManager()
    assert mgr.get_python_executable("modern") is not None
    assert mgr.get_python_executable("nonexistent_env_xyz") is None
