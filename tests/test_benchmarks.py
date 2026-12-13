"""Tests for Bugs4Q benchmark metadata, compatibility checker, and 10 student programs."""

import pytest

from benchmarks.benchmark_loader import (
    get_bugs4q_case_source,
    get_student_program,
    list_student_programs,
    load_bugs4q_metadata,
)
from benchmarks.bugs4q.runner import verify_bugs4q_case
from benchmarks.compatibility_checker import inspect_script_compatibility
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle


def test_twenty_bugs4q_entries_loaded_with_valid_files():
    df = load_bugs4q_metadata()
    assert len(df) == 20
    assert df["bug_id"].nunique() == 20
    assert df["issue_id"].notna().all()
    assert df["original_qiskit_version"].notna().all()

    first_id = str(df.iloc[0]["bug_id"])
    src = get_bugs4q_case_source(first_id)
    assert len(src["buggy_code"]) > 10
    assert len(src["fixed_code"]) > 10


def test_compatibility_checker_flags_legacy_apis():
    df = load_bugs4q_metadata()
    # B4Q_13_6255 uses qiskit.opflow + execute + Aer
    row = df[df["bug_id"] == "B4Q_13_6255"].iloc[0]
    rep = inspect_script_compatibility(row["buggy_path"])
    assert not rep.likely_modern_compatible
    assert "qiskit_opflow" in rep.detected_legacy_apis

    # Execute in modern env -> must record COMPATIBILITY_ERROR rather than silently skipping
    ver = verify_bugs4q_case(row.to_dict(), env_name="modern", timeout_s=15)
    assert ver.compatibility_status == "COMPATIBILITY_ERROR"


def test_all_ten_student_programs_execute_and_pass_oracle():
    progs = list_student_programs()
    assert len(progs) == 10
    oracle = QuantumTestOracle(alpha=0.05, seed=42)

    for idx, prog in enumerate(progs):
        inp = prog.valid_inputs[0]
        qc = prog.build(inp)
        exp = prog.get_expected_distribution(inp)
        assert sum(exp.values()) == pytest.approx(1.0)

        sim = run_simulation(qc, shots=1000, noise_model="ideal", seed=42 + idx)
        res = oracle.evaluate_against_expected(sim.counts, exp, seed=42 + idx)
        assert res.passed, f"Student program {prog.program_id} ({inp}) failed: {res.explanation}"

    with pytest.raises(ValueError):
        get_student_program("nonexistent")
