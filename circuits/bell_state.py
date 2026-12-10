"""Bell State quantum circuit definition and metadata."""

from __future__ import annotations

from typing import Any

from qiskit import QuantumCircuit


def build_bell_state(measure: bool = True) -> QuantumCircuit:
    """Build the two-qubit Bell state (|00> + |11>) / sqrt(2).

    Bitstring convention (Qiskit little-endian):
    Classical bit c[1] corresponds to qubit 1 (leftmost bit in displayed string)
    and classical bit c[0] corresponds to qubit 0 (rightmost bit in displayed string).
    """
    qc = QuantumCircuit(2, 2, name="bell_state")
    qc.h(0)
    qc.cx(0, 1)
    if measure:
        qc.barrier()
        qc.measure([0, 1], [0, 1])
    validate_bell_circuit(qc, require_measurement=measure)
    return qc


def validate_bell_circuit(circuit: QuantumCircuit, require_measurement: bool = True) -> bool:
    """Validate qubit and classical bit counts for the Bell state circuit."""
    if circuit.num_qubits != 2:
        raise ValueError(f"Bell state circuit must have 2 qubits, got {circuit.num_qubits}.")
    if circuit.num_clbits != 2:
        raise ValueError(f"Bell state circuit must have 2 classical bits, got {circuit.num_clbits}.")
    if require_measurement:
        meas_count = sum(1 for inst in circuit.data if inst.operation.name == "measure")
        if meas_count != 2:
            raise ValueError(f"Bell state circuit must contain 2 measurements, got {meas_count}.")
    return True


def get_expected_distribution() -> dict[str, float]:
    """Return the exact ideal measurement probability distribution for the Bell state."""
    return {
        "00": 0.5,
        "01": 0.0,
        "10": 0.0,
        "11": 0.5,
    }


def get_circuit_diagram(circuit: QuantumCircuit | None = None) -> str:
    """Return an ASCII text diagram of the Bell state circuit."""
    target = circuit if circuit is not None else build_bell_state()
    return str(target.draw(output="text"))


def get_metadata() -> dict[str, Any]:
    """Return structured metadata for the Bell state circuit."""
    qc = build_bell_state()
    ops = qc.count_ops()
    return {
        "name": "bell_state",
        "display_name": "Bell State (Phi+)",
        "num_qubits": qc.num_qubits,
        "num_clbits": qc.num_clbits,
        "depth": qc.depth(),
        "gate_counts": {k: int(v) for k, v in ops.items()},
        "bitstring_order": "c1 c0 (little-endian: c[0]=q[0] is rightmost)",
        "expected_distribution": get_expected_distribution(),
        "description": "Two-qubit maximally entangled Bell state (|00> + |11>)/sqrt(2).",
    }
