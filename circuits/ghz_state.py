"""Three-qubit GHZ State quantum circuit definition and metadata."""

from __future__ import annotations

from typing import Any

from qiskit import QuantumCircuit


def build_ghz_state(num_qubits: int = 3, measure: bool = True) -> QuantumCircuit:
    """Build a three-qubit (or N-qubit) GHZ state (|000> + |111>) / sqrt(2).

    Bitstring convention (Qiskit little-endian):
    c[2] c[1] c[0], where c[0] is qubit 0 (rightmost character).
    """
    if num_qubits < 2:
        raise ValueError(f"GHZ state requires at least 2 qubits, got {num_qubits}.")
    qc = QuantumCircuit(num_qubits, num_qubits, name="ghz_state")
    qc.h(0)
    for target in range(1, num_qubits):
        qc.cx(0, target)
    if measure:
        qc.barrier()
        qc.measure(list(range(num_qubits)), list(range(num_qubits)))
    validate_ghz_circuit(qc, expected_qubits=num_qubits, require_measurement=measure)
    return qc


def validate_ghz_circuit(
    circuit: QuantumCircuit,
    expected_qubits: int = 3,
    require_measurement: bool = True,
) -> bool:
    """Validate qubit and classical bit counts for the GHZ state circuit."""
    if circuit.num_qubits != expected_qubits:
        raise ValueError(
            f"GHZ state circuit must have {expected_qubits} qubits, got {circuit.num_qubits}."
        )
    if circuit.num_clbits != expected_qubits:
        raise ValueError(
            f"GHZ state circuit must have {expected_qubits} classical bits, got {circuit.num_clbits}."
        )
    if require_measurement:
        meas_count = sum(1 for inst in circuit.data if inst.operation.name == "measure")
        if meas_count != expected_qubits:
            raise ValueError(
                f"GHZ state circuit must contain {expected_qubits} measurements, got {meas_count}."
            )
    return True


def get_expected_distribution(num_qubits: int = 3) -> dict[str, float]:
    """Return the exact ideal measurement probability distribution for the GHZ state."""
    all_zeros = "0" * num_qubits
    all_ones = "1" * num_qubits
    dist: dict[str, float] = {}
    for i in range(2**num_qubits):
        bitstring = format(i, f"0{num_qubits}b")
        dist[bitstring] = 0.5 if bitstring in (all_zeros, all_ones) else 0.0
    return dist


def get_circuit_diagram(circuit: QuantumCircuit | None = None) -> str:
    """Return an ASCII text diagram of the GHZ state circuit."""
    target = circuit if circuit is not None else build_ghz_state()
    return str(target.draw(output="text"))


def get_metadata(num_qubits: int = 3) -> dict[str, Any]:
    """Return structured metadata for the GHZ state circuit."""
    qc = build_ghz_state(num_qubits=num_qubits)
    ops = qc.count_ops()
    return {
        "name": "ghz_state",
        "display_name": f"{num_qubits}-Qubit GHZ State",
        "num_qubits": qc.num_qubits,
        "num_clbits": qc.num_clbits,
        "depth": qc.depth(),
        "gate_counts": {k: int(v) for k, v in ops.items()},
        "bitstring_order": "c2 c1 c0 (little-endian: c[0]=q[0] is rightmost)",
        "expected_distribution": get_expected_distribution(num_qubits=num_qubits),
        "description": f"{num_qubits}-qubit Greenberger-Horne-Zeilinger state (|0...0> + |1...1>)/sqrt(2).",
    }
