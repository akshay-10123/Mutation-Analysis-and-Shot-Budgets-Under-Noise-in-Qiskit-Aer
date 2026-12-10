"""Tests for quantum mutation operators, generation validity, equivalence, and scoring."""

import numpy as np
import pytest

from circuits.circuit_loader import get_expected_distribution, load_circuit
from mutation_testing.mutant_generator import MutantGenerator, validate_mutated_circuit
from mutation_testing.mutation_analyzer import (
    MutantEvaluation,
    analyze_mutants,
    compute_mutation_score,
    summarize_evaluations,
)
from mutation_testing.mutation_engine import MutationEngine
from mutation_testing.mutation_operators import (
    apply_cnot_mutation,
    apply_gate_deletion,
    apply_gate_insertion,
    apply_gate_inversion,
    apply_gate_replacement,
    apply_parameter_mutation,
)


def test_all_six_mutation_operators_preserve_validity():
    bell = load_circuit("bell_state")
    tele = load_circuit("quantum_teleportation")
    rng = np.random.default_rng(42)

    for idx, (op_fn, target) in enumerate(
        [
            (apply_gate_deletion, bell),
            (apply_gate_replacement, bell),
            (apply_gate_insertion, bell),
            (apply_gate_inversion, tele),
            (apply_parameter_mutation, tele),
            (apply_cnot_mutation, tele),
        ]
    ):
        mut, rec = op_fn(target.copy(), rng, f"M_{idx}")
        ok, err = validate_mutated_circuit(target, mut)
        assert ok, f"Operator {rec.operator} produced invalid circuit: {err}"
        assert rec.mutant_id == f"M_{idx}"
        assert len(rec.qubit_indices) >= 1
        assert all(0 <= q < target.num_qubits for q in rec.qubit_indices)


def test_mutant_generation_reproducibility_and_original_preserved():
    ghz = load_circuit("ghz_state")
    orig_ops = ghz.count_ops()
    gen = MutantGenerator(seed=123)

    m1 = gen.generate_mutants(ghz, num_mutants=8, seed=123)
    m2 = gen.generate_mutants(ghz, num_mutants=8, seed=123)

    assert len(m1) == 8
    assert [m.mutant_id for m in m1] == [m.mutant_id for m in m2]
    assert ghz.count_ops() == orig_ops


def test_equivalent_vs_survived_distinction():
    bell = load_circuit("bell_state")
    rng = np.random.default_rng(99)
    # h.inverse() == h on Bell state -> mathematically equivalent
    mut_circ, rec = apply_gate_inversion(bell.copy(), rng, "M_BELL_INV")
    # Force target to HGate if CX was picked, or verify both H and CX are self-inverse!
    from mutation_testing.mutant_generator import Mutant

    mutant = Mutant(mutant_id="M_BELL_INV", circuit=mut_circ, record=rec)
    evals, summary = analyze_mutants(
        original_circuit=bell,
        mutants=[mutant],
        shots=500,
        noise_model="ideal",
        seed=42,
        check_equivalence=True,
        expected_distribution=get_expected_distribution("bell_state"),
    )
    assert len(evals) == 1
    assert evals[0].classification == "EQUIVALENT"
    assert summary.equivalent_mutants == 1
    assert summary.survived_mutants == 0
    assert summary.mutation_score == 0.0


def test_empty_mutant_list_and_score_edge_cases():
    bell = load_circuit("bell_state")
    evals, summary = analyze_mutants(bell, [], shots=200)
    assert evals == []
    assert summary.total_mutants == 0
    assert summary.mutation_score == 0.0

    # All killed
    assert compute_mutation_score(killed_mutants=5, valid_mutants=5, equivalent_mutants=0) == pytest.approx(100.0)
    # None killed
    assert compute_mutation_score(killed_mutants=0, valid_mutants=5, equivalent_mutants=0) == pytest.approx(0.0)
    # Equivalent excluded from denominator
    assert compute_mutation_score(killed_mutants=4, valid_mutants=6, equivalent_mutants=2) == pytest.approx(100.0)
    # All valid mutants equivalent -> safe zero
    assert compute_mutation_score(killed_mutants=0, valid_mutants=3, equivalent_mutants=3) == pytest.approx(0.0)


def test_mutation_engine_campaign_on_teleportation():
    tele = load_circuit("quantum_teleportation")
    exp = get_expected_distribution("quantum_teleportation")
    engine = MutationEngine(seed=42)
    camp = engine.run_campaign(
        original_circuit=tele,
        num_mutants=6,
        shots=1000,
        expected_distribution=exp,
        seed=42,
    )
    assert camp.summary.total_mutants == 6
    assert camp.summary.valid_mutants == 6
    assert camp.summary.killed_mutants >= 1
    assert 0.0 <= camp.summary.mutation_score <= 100.0
    # Verify summarize_evaluations matches
    resum = summarize_evaluations("quantum_teleportation", camp.evaluations)
    assert resum.mutation_score == pytest.approx(camp.summary.mutation_score)
