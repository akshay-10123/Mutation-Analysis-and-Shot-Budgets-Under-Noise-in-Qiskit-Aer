"""Tests for Muskit compatibility assessment, adapter, and empirical comparison."""

from circuits.circuit_loader import get_expected_distribution, load_circuit
from mutation_testing.mutant_generator import validate_mutated_circuit
from mutation_testing.muskit_adapter import MuskitAdapter, check_muskit_compatibility
from mutation_testing.muskit_comparison import compare_muskit_vs_custom


def test_muskit_compatibility_assessment_and_generation():
    compat = check_muskit_compatibility()
    assert compat.native_execution_supported is False
    assert compat.legacy_qiskit.startswith("0.26.2")
    assert len(compat.breaking_incompatibilities) >= 2

    bell = load_circuit("bell_state")
    adapter = MuskitAdapter(seed=42)
    mutants = adapter.generate_mutants(bell, max_mutants=6, seed=42)
    assert len(mutants) == 6
    for m in mutants:
        ok, err = validate_mutated_circuit(bell, m.circuit)
        assert ok, err
        assert m.record.operator in {"muskit_add", "muskit_remove", "muskit_replace"}


def test_muskit_vs_custom_comparison():
    bell = load_circuit("bell_state")
    exp = get_expected_distribution("bell_state")
    df, details = compare_muskit_vs_custom(
        bell, expected_distribution=exp, num_mutants=6, shots=500, seed=42
    )
    assert len(df) == 2
    assert set(df["num_operators"]) == {3, 6}
    assert "compatibility" in details
