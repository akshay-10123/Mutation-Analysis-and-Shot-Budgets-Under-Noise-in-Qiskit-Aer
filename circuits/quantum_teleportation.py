"""Three-qubit Quantum Teleportation circuit definition and metadata."""

from __future__ import annotations

import math
from typing import Any

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister


def build_quantum_teleportation(
    theta: float = math.pi / 3,
    phi: float = 0.5,
    lam: float = 0.25,
    measurement_basis: str = "Z",
    measure: bool = True,
) -> QuantumCircuit:
    """Build a standard 3-qubit quantum teleportation circuit.

    Qubit layout:
        q[0]: Alice's message qubit prepared in U(theta, phi, lam)|0>
        q[1]: Alice's entangled ancilla qubit
        q[2]: Bob's target qubit receiving the teleported state

    Classical bit convention (Qiskit little-endian c[2] c[1] c[0]):
        c[0]: Alice's measurement of q[0] (controls conditional Z on q[2])
        c[1]: Alice's measurement of q[1] (controls conditional X on q[2])
        c[2]: Bob's final measurement of q[2] (leftmost bit in bitstring)
    """
    basis = measurement_basis.upper()
    if basis not in {"Z", "X", "Y", "INVERSE"}:
        raise ValueError(
            f"Unsupported measurement_basis '{measurement_basis}'. Choose from 'Z', 'X', 'Y', 'INVERSE'."
        )

    qr = QuantumRegister(3, "q")
    cr = ClassicalRegister(3, "c")
    qc = QuantumCircuit(qr, cr, name="quantum_teleportation")

    # 1. State preparation on qubit 0: |psi> = Rz(phi) Ry(theta) |0>
    # Note: Using explicit Ry and Rz gates makes parameter mutation meaningful
    # across both amplitude (theta) and phase (phi) degrees of freedom.
    qc.ry(theta, qr[0])
    qc.rz(phi, qr[0])
    if abs(lam) > 1e-12:
        qc.p(lam, qr[0])
    qc.barrier(label="prep")

    # 2. Entanglement generation between q[1] and q[2]: (|00> + |11>) / sqrt(2)
    qc.h(qr[1])
    qc.cx(qr[1], qr[2])
    qc.barrier(label="entangle")

    # 3. Bell-basis measurement on Alice's qubits q[0] and q[1]
    qc.cx(qr[0], qr[1])
    qc.h(qr[0])
    qc.barrier(label="bell_meas")
    qc.measure(qr[0], cr[0])
    qc.measure(qr[1], cr[1])

    # 4. Classical feed-forward corrections on Bob's qubit q[2]
    with qc.if_test((cr[1], 1)):
        qc.x(qr[2])
    with qc.if_test((cr[0], 1)):
        qc.z(qr[2])

    # 5. Optional basis rotation before final measurement on Bob's qubit
    if basis == "X":
        qc.h(qr[2])
    elif basis == "Y":
        qc.sdg(qr[2])
        qc.h(qr[2])
    elif basis == "INVERSE":
        if abs(lam) > 1e-12:
            qc.p(-lam, qr[2])
        qc.rz(-phi, qr[2])
        qc.ry(-theta, qr[2])

    if measure:
        qc.measure(qr[2], cr[2])

    validate_teleportation_circuit(qc, require_final_measurement=measure)
    return qc


def validate_teleportation_circuit(
    circuit: QuantumCircuit,
    require_final_measurement: bool = True,
) -> bool:
    """Validate qubit and classical bit counts for the teleportation circuit."""
    if circuit.num_qubits != 3:
        raise ValueError(
            f"Teleportation circuit must have 3 qubits, got {circuit.num_qubits}."
        )
    if circuit.num_clbits != 3:
        raise ValueError(
            f"Teleportation circuit must have 3 classical bits, got {circuit.num_clbits}."
        )
    meas_count = sum(1 for inst in circuit.data if inst.operation.name == "measure")
    expected_meas = 3 if require_final_measurement else 2
    if meas_count != expected_meas:
        raise ValueError(
            f"Teleportation circuit must contain {expected_meas} measurements, got {meas_count}."
        )
    return True


def get_expected_distribution(
    theta: float = math.pi / 3,
    phi: float = 0.5,
    lam: float = 0.25,
    measurement_basis: str = "Z",
) -> dict[str, float]:
    """Compute the exact ideal 3-bit measurement distribution (c[2] c[1] c[0]).

    Alice's Bell-basis outcomes c[1]c[0] in {'00','01','10','11'} occur with
    probability 0.25 each, independent of Bob's reconstructed state |psi>.
    """
    basis = measurement_basis.upper()
    if basis == "Z":
        p_bob_0 = math.cos(theta / 2.0) ** 2
    elif basis == "X":
        p_bob_0 = 0.5 * (1.0 + math.sin(theta) * math.cos(phi + lam))
    elif basis == "Y":
        p_bob_0 = 0.5 * (1.0 + math.sin(theta) * math.sin(phi + lam))
    elif basis == "INVERSE":
        p_bob_0 = 1.0
    else:
        raise ValueError(f"Unsupported measurement_basis '{measurement_basis}'.")

    p_bob_1 = 1.0 - p_bob_0
    dist: dict[str, float] = {}
    for bob_bit, p_bob in (("0", p_bob_0), ("1", p_bob_1)):
        for alice_bits in ("00", "01", "10", "11"):
            bitstring = f"{bob_bit}{alice_bits}"
            dist[bitstring] = 0.25 * p_bob
    return dict(sorted(dist.items()))


def get_bob_marginal_distribution(counts: dict[str, int]) -> dict[str, float]:
    """Extract Bob's qubit marginal probabilities P(c[2]=0) and P(c[2]=1) from 3-bit counts."""
    total = sum(counts.values())
    if total == 0:
        return {"0": 0.0, "1": 0.0}
    p0 = sum(cnt for bits, cnt in counts.items() if bits.replace(" ", "")[0] == "0") / total
    p1 = sum(cnt for bits, cnt in counts.items() if bits.replace(" ", "")[0] == "1") / total
    return {"0": p0, "1": p1}


def get_circuit_diagram(circuit: QuantumCircuit | None = None) -> str:
    """Return an ASCII text diagram of the teleportation circuit."""
    target = circuit if circuit is not None else build_quantum_teleportation()
    return str(target.draw(output="text"))


def get_metadata(
    theta: float = math.pi / 3,
    phi: float = 0.5,
    lam: float = 0.25,
    measurement_basis: str = "Z",
) -> dict[str, Any]:
    """Return structured metadata for the teleportation circuit."""
    qc = build_quantum_teleportation(
        theta=theta, phi=phi, lam=lam, measurement_basis=measurement_basis
    )
    ops = qc.count_ops()
    return {
        "name": "quantum_teleportation",
        "display_name": "Quantum Teleportation (3-Qubit)",
        "num_qubits": qc.num_qubits,
        "num_clbits": qc.num_clbits,
        "depth": qc.depth(),
        "gate_counts": {k: int(v) for k, v in ops.items()},
        "bitstring_order": "c2 c1 c0 (c[2]=Bob target, c[1]=q1, c[0]=q0)",
        "parameters": {
            "theta": theta,
            "phi": phi,
            "lam": lam,
            "measurement_basis": measurement_basis,
        },
        "expected_distribution": get_expected_distribution(
            theta=theta, phi=phi, lam=lam, measurement_basis=measurement_basis
        ),
        "description": (
            "Standard 3-qubit quantum teleportation with state preparation, "
            "Bell pair entanglement, Bell measurement, and dynamic if_test corrections."
        ),
    }
