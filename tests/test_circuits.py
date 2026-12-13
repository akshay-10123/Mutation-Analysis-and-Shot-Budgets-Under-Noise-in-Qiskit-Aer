"""Unit and integration tests for quantum circuit definitions and bitstring ordering."""

import math
import pytest
from qiskit import QuantumCircuit

from circuits.bell_state import build_bell_state, get_expected_distribution as bell_expected
from circuits.circuit_loader import get_circuit_metadata, load_circuit
from circuits.ghz_state import build_ghz_state, get_expected_distribution as ghz_expected
from circuits.quantum_teleportation import (
    build_quantum_teleportation,
    get_bob_marginal_distribution,
    get_expected_distribution as teleport_expected,
)
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle


def test_bell_state_structure_and_ideal_simulation():
    qc = build_bell_state()
    assert qc.num_qubits == 2
    assert qc.num_clbits == 2
    exp = bell_expected()
    assert exp == {"00": 0.5, "01": 0.0, "10": 0.0, "11": 0.5}

    sim = run_simulation(qc, shots=2000, noise_model="ideal", seed=42)
    assert sum(sim.counts.values()) == 2000
    assert set(sim.counts.keys()).issubset({"00", "11"})
    oracle = QuantumTestOracle(alpha=0.05, seed=42)
    res = oracle.evaluate_against_expected(sim.counts, exp, seed=42)
    assert res.passed
    assert res.status == "PASS"


def test_ghz_state_structure_and_ideal_simulation():
    qc = build_ghz_state(num_qubits=3)
    assert qc.num_qubits == 3
    assert qc.num_clbits == 3
    exp = ghz_expected(3)
    assert exp["000"] == 0.5
    assert exp["111"] == 0.5
    assert sum(v for k, v in exp.items() if k not in ("000", "111")) == 0.0

    sim = run_simulation(qc, shots=2000, noise_model="ideal", seed=42)
    assert set(sim.counts.keys()).issubset({"000", "111"})
    oracle = QuantumTestOracle(alpha=0.05, seed=42)
    res = oracle.evaluate_against_expected(sim.counts, exp, seed=42)
    assert res.passed


def test_quantum_teleportation_z_and_inverse_bases():
    theta = math.pi / 3
    phi = 0.5
    lam = 0.25

    qc_z = build_quantum_teleportation(theta=theta, phi=phi, lam=lam, measurement_basis="Z")
    assert qc_z.num_qubits == 3
    assert qc_z.num_clbits == 3
    sim_z = run_simulation(qc_z, shots=2000, noise_model="ideal", seed=42)
    bob_z = get_bob_marginal_distribution(sim_z.counts)
    assert abs(bob_z["0"] - (math.cos(theta / 2) ** 2)) < 0.05
    assert abs(bob_z["1"] - (math.sin(theta / 2) ** 2)) < 0.05

    oracle = QuantumTestOracle(alpha=0.05, seed=42)
    exp_z = teleport_expected(theta=theta, phi=phi, lam=lam, measurement_basis="Z")
    res_z = oracle.evaluate_against_expected(sim_z.counts, exp_z, seed=42)
    assert res_z.passed

    qc_inv = build_quantum_teleportation(theta=theta, phi=phi, lam=lam, measurement_basis="INVERSE")
    sim_inv = run_simulation(qc_inv, shots=1000, noise_model="ideal", seed=42)
    bob_inv = get_bob_marginal_distribution(sim_inv.counts)
    assert bob_inv["0"] == pytest.approx(1.0)
    assert bob_inv["1"] == pytest.approx(0.0)

    for basis in ("X", "Y"):
        qc_b = build_quantum_teleportation(theta=theta, phi=phi, lam=lam, measurement_basis=basis)
        sim_b = run_simulation(qc_b, shots=2000, noise_model="ideal", seed=42)
        exp_b = teleport_expected(theta=theta, phi=phi, lam=lam, measurement_basis=basis)
        res_b = oracle.evaluate_against_expected(sim_b.counts, exp_b, seed=42)
        assert res_b.passed, f"Teleportation basis {basis} failed oracle: {res_b.explanation}"


def test_qiskit_little_endian_bitstring_ordering():
    qc = QuantumCircuit(2, 2)
    qc.x(0)  # qubit 0 -> |1>, qubit 1 -> |0> => Qiskit bitstring "01" (c[1]c[0])
    qc.measure([0, 1], [0, 1])
    sim = run_simulation(qc, shots=200, noise_model="ideal", seed=7)
    assert sim.counts == {"01": 200}


def test_circuit_loader_metadata_and_invalid_name():
    meta = get_circuit_metadata("bell_state")
    assert meta["num_qubits"] == 2
    assert "expected_distribution" in meta
    with pytest.raises(ValueError):
        load_circuit("nonexistent_circuit")
