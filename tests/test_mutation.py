"""Tests for quantum mutation operators, generation validity, equivalence, and scoring."""

import math

import numpy as np
import pandas as pd
import pytest
from qiskit import QuantumCircuit

from analysis.report_generator import generate_markdown_report
from analysis.result_analyzer import summarize_mutation_dataframe
from circuits.circuit_loader import get_expected_distribution, load_circuit
from mutation_testing.mutant_generator import Mutant, MutantGenerator, validate_mutated_circuit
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
from visualization.mutation_plots import compute_operator_score_rows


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
    eq_circ = bell.copy()
    new_data = list(eq_circ.data)
    from qiskit.circuit import CircuitInstruction
    from qiskit.circuit.library import ZGate

    new_data.insert(2, CircuitInstruction(ZGate(), [eq_circ.qubits[0]], ()))
    mut_circ = QuantumCircuit(*eq_circ.qregs, *eq_circ.cregs, name="M_BELL_Z_EQ")
    for inst in new_data:
        mut_circ.append(inst.operation, inst.qubits, inst.clbits)

    from mutation_testing.mutation_operators import MutationRecord

    rec = MutationRecord(
        mutant_id="M_BELL_Z_EQ",
        circuit_name="bell_state",
        operator="gate_insertion",
        original_gate="NONE",
        mutated_gate="z",
        qubit_indices=[0],
        instruction_index=2,
        description="Insert Z on qubit 0.",
    )
    mutant = Mutant(mutant_id="M_BELL_Z_EQ", circuit=mut_circ, record=rec)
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
    assert summary.operator_breakdown["gate_insertion"]["mutation_score"] is None
    assert summary.operator_breakdown["gate_insertion"]["mutation_score_display"] == "N/A"


def test_gate_inversion_meaningful_gates_and_self_inverse_rejection():
    rng = np.random.default_rng(17)

    bell = load_circuit("bell_state")
    with pytest.raises(ValueError, match="no eligible non-self-inverse"):
        apply_gate_inversion(bell.copy(), rng, "M_BELL_FAIL")

    pauli_qc = QuantumCircuit(2, 2, name="pauli_only")
    pauli_qc.h(0)
    pauli_qc.x(0)
    pauli_qc.y(1)
    pauli_qc.z(1)
    pauli_qc.cx(0, 1)
    pauli_qc.measure([0, 1], [0, 1])
    with pytest.raises(ValueError, match="no eligible non-self-inverse"):
        apply_gate_inversion(pauli_qc.copy(), rng, "M_PAULI_FAIL")

    cases = [
        ("s", lambda q: q.s(0), "sdg", []),
        ("sdg", lambda q: q.sdg(0), "s", []),
        ("t", lambda q: q.t(0), "tdg", []),
        ("tdg", lambda q: q.tdg(0), "t", []),
        ("rx", lambda q: q.rx(math.pi / 4, 0), "rx", [-math.pi / 4]),
        ("ry", lambda q: q.ry(math.pi / 3, 0), "ry", [-math.pi / 3]),
        ("rz", lambda q: q.rz(0.75, 0), "rz", [-0.75]),
    ]
    for orig_name, add_gate, expected_inv_name, expected_params in cases:
        qc = QuantumCircuit(1, 1, name=f"inv_{orig_name}")
        add_gate(qc)
        qc.measure(0, 0)
        orig_snapshot = qc.copy()

        mut_qc, rec = apply_gate_inversion(qc, rng, f"M_{orig_name}")
        ok, err = validate_mutated_circuit(orig_snapshot, mut_qc)
        assert ok, err
        assert qc.data[0].operation.name == orig_name
        mut_op = mut_qc.data[0].operation
        assert mut_op.name == expected_inv_name
        assert rec.operator == "gate_inversion"
        if expected_params:
            assert float(mut_op.params[0]) == pytest.approx(expected_params[0])


def test_gate_inversion_never_generates_unchanged_and_kills_under_aer():
    bell = load_circuit("bell_state")
    gen = MutantGenerator(seed=42)
    bell_inv_mutants = gen.generate_mutants(
        bell, operators=["gate_inversion"], num_mutants=5, seed=42
    )
    assert bell_inv_mutants == []

    tele_x = load_circuit("quantum_teleportation", measurement_basis="X")
    exp_x = get_expected_distribution("quantum_teleportation", measurement_basis="X")
    engine = MutationEngine(seed=42)
    camp = engine.run_campaign(
        original_circuit=tele_x,
        operators=["gate_inversion"],
        num_mutants=3,
        shots=2000,
        expected_distribution=exp_x,
        seed=42,
    )
    assert camp.summary.total_mutants == 3
    assert camp.summary.valid_mutants == 3
    assert camp.summary.killed_mutants >= 1
    assert camp.summary.operator_breakdown["gate_inversion"]["mutation_score"] > 0.0


def test_missing_and_non_killable_operators_report_na_not_zero():
    df = pd.DataFrame(
        [
            {"operator": "gate_deletion", "classification": "KILLED", "tvd": 0.5},
            {"operator": "gate_inversion", "classification": "EQUIVALENT", "tvd": 0.0},
        ]
    )
    rows = {r["operator"]: r for r in compute_operator_score_rows(df)}
    assert rows["gate_deletion"]["label"] == "100.0%"
    assert rows["gate_inversion"]["label"] == "N/A"
    assert rows["gate_inversion"]["mutation_score"] is None
    assert rows["parameter_mutation"]["label"] == "N/A"
    assert rows["parameter_mutation"]["mutation_score"] is None

    summary = summarize_mutation_dataframe(df)
    by_op = summary["by_operator"].set_index("operator")
    assert by_op.loc["gate_inversion", "mutation_score_display"] == "N/A"

    md = generate_markdown_report(mutation_df=df)
    assert "| gate_inversion | 1 | 0 | 0 | 1 | N/A |" in md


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
