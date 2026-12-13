"""Ten independently testable student quantum programs with input/output specifications."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.quantum_info import Statevector


@dataclass
class StudentProgramSpec:
    """Formal specification for an independently testable student quantum program."""

    program_id: str
    name: str
    description: str
    num_qubits: int
    num_clbits: int
    input_qubits: list[int]
    output_qubits: list[int]
    valid_inputs: list[str]
    builder: Callable[[str], QuantumCircuit]
    expected_fn: Callable[[str], dict[str, float]]
    tags: list[str] = field(default_factory=list)

    def build(self, input_spec: str | None = None) -> QuantumCircuit:
        """Build a QuantumCircuit for the given input specification."""
        chosen = self.valid_inputs[0] if input_spec is None else str(input_spec)
        if chosen not in self.valid_inputs:
            raise ValueError(
                f"Invalid input '{chosen}' for {self.program_id}. Valid: {self.valid_inputs}."
            )
        return self.builder(chosen)

    def get_expected_distribution(self, input_spec: str | None = None) -> dict[str, float]:
        """Return exact ideal output probability distribution for the given input."""
        chosen = self.valid_inputs[0] if input_spec is None else str(input_spec)
        if chosen not in self.valid_inputs:
            raise ValueError(
                f"Invalid input '{chosen}' for {self.program_id}. Valid: {self.valid_inputs}."
            )
        return self.expected_fn(chosen)

    def full_io_specification(self) -> dict[str, dict[str, float]]:
        """Return complete mapping {input_spec: {output_bitstring: probability}}."""
        return {inp: self.expected_fn(inp) for inp in self.valid_inputs}


def _statevector_expected(circuit_no_meas: QuantumCircuit) -> dict[str, float]:
    """Compute exact full-bitstring probability dict from a measurement-free circuit."""
    sv = Statevector.from_instruction(circuit_no_meas)
    probs = sv.probabilities_dict()
    n = circuit_no_meas.num_qubits
    return {format(i, f"0{n}b"): float(probs.get(format(i, f"0{n}b"), 0.0)) for i in range(2**n)}


# 1. Quantum Random Number Generator (QRNG)
def _build_qrng(input_spec: str, measure: bool = True) -> QuantumCircuit:
    n = 3
    qc = QuantumCircuit(n, n, name=f"student_qrng_{input_spec}")
    for idx, bit in enumerate(reversed(input_spec)):
        if bit == "1":
            qc.x(idx)
    qc.h(range(n))
    if measure:
        qc.measure(range(n), range(n))
    return qc


def _exp_qrng(input_spec: str) -> dict[str, float]:
    return {format(i, "03b"): 0.125 for i in range(8)}


# 2. Bell Measurement (prepares Bell states and measures in computational or Bell basis)
def _build_bell_measurement(input_spec: str, measure: bool = True) -> QuantumCircuit:
    # input_spec in {"00", "01", "10", "11"} encodes computational basis input -> Bell state
    qc = QuantumCircuit(2, 2, name=f"student_bell_meas_{input_spec}")
    if input_spec[1] == "1":
        qc.x(0)
    if input_spec[0] == "1":
        qc.x(1)
    qc.h(0)
    qc.cx(0, 1)
    if measure:
        qc.measure([0, 1], [0, 1])
    return qc


def _exp_bell_measurement(input_spec: str) -> dict[str, float]:
    return _statevector_expected(_build_bell_measurement(input_spec, measure=False))


# 3. GHZ Generation
def _build_ghz(input_spec: str, measure: bool = True) -> QuantumCircuit:
    qc = QuantumCircuit(3, 3, name=f"student_ghz_{input_spec}")
    for idx, bit in enumerate(reversed(input_spec)):
        if bit == "1":
            qc.x(idx)
    qc.h(0)
    qc.cx(0, 1)
    qc.cx(0, 2)
    if measure:
        qc.measure([0, 1, 2], [0, 1, 2])
    return qc


def _exp_ghz(input_spec: str) -> dict[str, float]:
    return _statevector_expected(_build_ghz(input_spec, measure=False))


# 4. Quantum Teleportation (input_spec encodes 2-bit basis-state prep on q0: "00"=|0>, "01"=|1>, "10"=|+>, "11"=|->)
def _build_teleportation(input_spec: str) -> QuantumCircuit:
    qr = QuantumRegister(3, "q")
    cr = ClassicalRegister(3, "c")
    qc = QuantumCircuit(qr, cr, name=f"student_teleport_{input_spec}")
    # Prepare |0>, |1>, |+>, or |-> on q[0]
    if input_spec == "01":
        qc.x(qr[0])
    elif input_spec == "10":
        qc.h(qr[0])
    elif input_spec == "11":
        qc.x(qr[0])
        qc.h(qr[0])
    qc.h(qr[1])
    qc.cx(qr[1], qr[2])
    qc.cx(qr[0], qr[1])
    qc.h(qr[0])
    qc.measure(qr[0], cr[0])
    qc.measure(qr[1], cr[1])
    with qc.if_test((cr[1], 1)):
        qc.x(qr[2])
    with qc.if_test((cr[0], 1)):
        qc.z(qr[2])
    # Measure in X basis if input was |+> or |-> so teleported phase is tested!
    if input_spec in ("10", "11"):
        qc.h(qr[2])
    qc.measure(qr[2], cr[2])
    return qc


def _exp_teleportation(input_spec: str) -> dict[str, float]:
    # c[2] is deterministic for all 4 inputs under Z (00,01) or X (10,11) basis
    bob_bit = "0" if input_spec in ("00", "10") else "1"
    dist: dict[str, float] = {}
    for i in range(8):
        b = format(i, "03b")
        dist[b] = 0.25 if b[0] == bob_bit else 0.0
    return dist


# 5. Deutsch-Jozsa (2 input qubits + 1 ancilla; input_spec selects oracle type)
def _build_deutsch_jozsa(input_spec: str, measure: bool = True) -> QuantumCircuit:
    # input_spec: "const_0", "const_1", "bal_q0", "bal_xor"
    qc = QuantumCircuit(3, 2, name=f"student_dj_{input_spec}")
    qc.x(2)
    qc.h([0, 1, 2])
    if input_spec == "const_1":
        qc.x(2)
    elif input_spec == "bal_q0":
        qc.cx(0, 2)
    elif input_spec == "bal_xor":
        qc.cx(0, 2)
        qc.cx(1, 2)
    qc.h([0, 1])
    if measure:
        qc.measure([0, 1], [0, 1])
    return qc


def _exp_deutsch_jozsa(input_spec: str) -> dict[str, float]:
    if input_spec in ("const_0", "const_1"):
        return {"00": 1.0, "01": 0.0, "10": 0.0, "11": 0.0}
    if input_spec == "bal_q0":
        return {"00": 0.0, "01": 1.0, "10": 0.0, "11": 0.0}
    return {"00": 0.0, "01": 0.0, "10": 0.0, "11": 1.0}


# 6. Bernstein-Vazirani (2-bit secret string s in {"00", "01", "10", "11"})
def _build_bernstein_vazirani(input_spec: str, measure: bool = True) -> QuantumCircuit:
    qc = QuantumCircuit(3, 2, name=f"student_bv_{input_spec}")
    qc.x(2)
    qc.h([0, 1, 2])
    for idx, bit in enumerate(reversed(input_spec)):
        if bit == "1":
            qc.cx(idx, 2)
    qc.h([0, 1])
    if measure:
        qc.measure([0, 1], [0, 1])
    return qc


def _exp_bernstein_vazirani(input_spec: str) -> dict[str, float]:
    return {b: (1.0 if b == input_spec else 0.0) for b in ("00", "01", "10", "11")}


# 7. Grover Search (2-qubit search for marked target in {"00", "01", "10", "11"})
def _build_grover(input_spec: str, measure: bool = True) -> QuantumCircuit:
    qc = QuantumCircuit(2, 2, name=f"student_grover_{input_spec}")
    qc.h([0, 1])
    # Phase oracle marking |input_spec>
    for idx, bit in enumerate(reversed(input_spec)):
        if bit == "0":
            qc.x(idx)
    qc.cz(0, 1)
    for idx, bit in enumerate(reversed(input_spec)):
        if bit == "0":
            qc.x(idx)
    # Diffusion operator
    qc.h([0, 1])
    qc.x([0, 1])
    qc.cz(0, 1)
    qc.x([0, 1])
    qc.h([0, 1])
    if measure:
        qc.measure([0, 1], [0, 1])
    return qc


def _exp_grover(input_spec: str) -> dict[str, float]:
    return _statevector_expected(_build_grover(input_spec, measure=False))


# 8. Quantum Fourier Transform (3-qubit QFT followed by inverse check or computational distribution)
def _build_qft(input_spec: str, measure: bool = True) -> QuantumCircuit:
    # 3-qubit QFT on basis state |input_spec> -> uniform amplitudes with basis-dependent phases;
    # To make output depend cleanly on input_spec in computational measurement, apply QFT then
    # a phase shift S on q0 before IQFT, or standard QFT on |input_spec> (measurable via X-basis H):
    # Wait: QFT|x> has uniform Z-probabilities; applying H on all qubits after QFT turns phases
    # into distinguishable bitstring distributions per input_spec!
    # Or standard QFT on |000>..|111> + IQFT? Wait: let's implement pure QFT circuit on |input_spec>,
    # and apply final H(0) to expose input-dependent phase interference, OR keep pure 3Q QFT.
    # Pure 3Q QFT already tests QFT gates (H, CP, SWAP); adding a controlled-Z phase readout or
    # measuring in X basis after QFT produces distinct input-output distributions!
    qc = QuantumCircuit(3, 3, name=f"student_qft_{input_spec}")
    for idx, bit in enumerate(reversed(input_spec)):
        if bit == "1":
            qc.x(idx)
    # Standard 3-qubit QFT
    qc.h(2)
    qc.cp(math.pi / 2, 1, 2)
    qc.cp(math.pi / 4, 0, 2)
    qc.h(1)
    qc.cp(math.pi / 2, 0, 1)
    qc.h(0)
    qc.swap(0, 2)
    # Basis rotation on qubit 2 exposes relative Fourier phase in measurement counts
    qc.h(2)
    if measure:
        qc.measure([0, 1, 2], [0, 1, 2])
    return qc


def _exp_qft(input_spec: str) -> dict[str, float]:
    return _statevector_expected(_build_qft(input_spec, measure=False))


# 9. SWAP Test (3 qubits: ancilla q0, state A on q1, state B on q2; measure ancilla c0)
def _build_swap_test(input_spec: str, measure: bool = True) -> QuantumCircuit:
    # input_spec is 2 chars for (q1, q2) in {"00", "01", "10", "11"} where "0"=|0>, "1"=|1>
    # Or {"00": (|0>,|0>), "01": (|0>,|1>), "10": (|+>,|0>), "11": (|+>,|+>)}
    qc = QuantumCircuit(3, 1, name=f"student_swap_test_{input_spec}")
    if input_spec == "01":
        qc.x(2)
    elif input_spec == "10":
        qc.h(1)
    elif input_spec == "11":
        qc.h(1)
        qc.h(2)
    qc.h(0)
    qc.cswap(0, 1, 2)
    qc.h(0)
    if measure:
        qc.measure(0, 0)
    return qc


def _exp_swap_test(input_spec: str) -> dict[str, float]:
    # P(0) = 0.5 * (1 + |<psi|phi>|^2)
    overlaps = {"00": 1.0, "01": 0.0, "10": 0.5, "11": 1.0}
    p0 = 0.5 * (1.0 + overlaps[input_spec])
    return {"0": p0, "1": 1.0 - p0}


# 10. Variational Circuit (2-qubit parameterized ansatz across angle regimes)
def _build_variational(input_spec: str, measure: bool = True) -> QuantumCircuit:
    # input_spec selects parameter vector preset
    presets: dict[str, tuple[float, float, float, float]] = {
        "00": (math.pi / 4, math.pi / 3, 0.5, math.pi / 6),
        "01": (math.pi / 2, math.pi / 4, 1.0, math.pi / 3),
        "10": (2 * math.pi / 3, math.pi / 6, 0.25, math.pi / 4),
        "11": (math.pi / 3, math.pi / 2, 0.75, math.pi / 5),
    }
    t0, t1, phi, t2 = presets[input_spec]
    qc = QuantumCircuit(2, 2, name=f"student_variational_{input_spec}")
    qc.ry(t0, 0)
    qc.ry(t1, 1)
    qc.cx(0, 1)
    qc.rz(phi, 0)
    qc.ry(t2, 1)
    qc.cx(1, 0)
    if measure:
        qc.measure([0, 1], [0, 1])
    return qc


def _exp_variational(input_spec: str) -> dict[str, float]:
    return _statevector_expected(_build_variational(input_spec, measure=False))


STUDENT_PROGRAMS: dict[str, StudentProgramSpec] = {
    "qrng": StudentProgramSpec(
        program_id="qrng",
        name="Quantum Random Number Generator",
        description="3-qubit uniform superposition RNG over 000..111.",
        num_qubits=3,
        num_clbits=3,
        input_qubits=[0, 1, 2],
        output_qubits=[0, 1, 2],
        valid_inputs=["000", "001", "010", "100", "111"],
        builder=_build_qrng,
        expected_fn=_exp_qrng,
        tags=["superposition", "rng"],
    ),
    "bell_measurement": StudentProgramSpec(
        program_id="bell_measurement",
        name="Bell State & Measurement",
        description="Prepares and measures orthogonal Bell states from 2-bit basis inputs.",
        num_qubits=2,
        num_clbits=2,
        input_qubits=[0, 1],
        output_qubits=[0, 1],
        valid_inputs=["00", "01", "10", "11"],
        builder=_build_bell_measurement,
        expected_fn=_exp_bell_measurement,
        tags=["entanglement", "bell"],
    ),
    "ghz_generation": StudentProgramSpec(
        program_id="ghz_generation",
        name="3-Qubit GHZ Generation",
        description="Generates 3-qubit GHZ entangled states across computational inputs.",
        num_qubits=3,
        num_clbits=3,
        input_qubits=[0, 1, 2],
        output_qubits=[0, 1, 2],
        valid_inputs=["000", "001", "010", "100"],
        builder=_build_ghz,
        expected_fn=_exp_ghz,
        tags=["entanglement", "ghz"],
    ),
    "quantum_teleportation": StudentProgramSpec(
        program_id="quantum_teleportation",
        name="Quantum Teleportation Protocol",
        description="3-qubit dynamic feed-forward teleportation for |0>, |1>, |+>, |-> states.",
        num_qubits=3,
        num_clbits=3,
        input_qubits=[0],
        output_qubits=[2],
        valid_inputs=["00", "01", "10", "11"],
        builder=_build_teleportation,
        expected_fn=_exp_teleportation,
        tags=["teleportation", "dynamic"],
    ),
    "deutsch_jozsa": StudentProgramSpec(
        program_id="deutsch_jozsa",
        name="Deutsch-Jozsa Algorithm",
        description="Distinguishes constant vs. balanced 2-bit Boolean oracles in one query.",
        num_qubits=3,
        num_clbits=2,
        input_qubits=[0, 1],
        output_qubits=[0, 1],
        valid_inputs=["const_0", "const_1", "bal_q0", "bal_xor"],
        builder=_build_deutsch_jozsa,
        expected_fn=_exp_deutsch_jozsa,
        tags=["oracle", "interference"],
    ),
    "bernstein_vazirani": StudentProgramSpec(
        program_id="bernstein_vazirani",
        name="Bernstein-Vazirani Algorithm",
        description="Recovers a 2-bit hidden linear oracle string s in a single query.",
        num_qubits=3,
        num_clbits=2,
        input_qubits=[0, 1],
        output_qubits=[0, 1],
        valid_inputs=["00", "01", "10", "11"],
        builder=_build_bernstein_vazirani,
        expected_fn=_exp_bernstein_vazirani,
        tags=["oracle", "hidden-string"],
    ),
    "grover_search": StudentProgramSpec(
        program_id="grover_search",
        name="2-Qubit Grover Search",
        description="Single-iteration Grover amplitude amplification locating marked target w.",
        num_qubits=2,
        num_clbits=2,
        input_qubits=[0, 1],
        output_qubits=[0, 1],
        valid_inputs=["00", "01", "10", "11"],
        builder=_build_grover,
        expected_fn=_exp_grover,
        tags=["search", "amplitude-amplification"],
    ),
    "qft": StudentProgramSpec(
        program_id="qft",
        name="3-Qubit Quantum Fourier Transform",
        description="3-qubit QFT with phase-exposing readout across basis inputs.",
        num_qubits=3,
        num_clbits=3,
        input_qubits=[0, 1, 2],
        output_qubits=[0, 1, 2],
        valid_inputs=["000", "001", "010", "101"],
        builder=_build_qft,
        expected_fn=_exp_qft,
        tags=["qft", "phase"],
    ),
    "swap_test": StudentProgramSpec(
        program_id="swap_test",
        name="Quantum SWAP Test",
        description="Measures overlap |<psi|phi>|^2 between two single-qubit states via ancilla.",
        num_qubits=3,
        num_clbits=1,
        input_qubits=[1, 2],
        output_qubits=[0],
        valid_inputs=["00", "01", "10", "11"],
        builder=_build_swap_test,
        expected_fn=_exp_swap_test,
        tags=["overlap", "cswap"],
    ),
    "variational_circuit": StudentProgramSpec(
        program_id="variational_circuit",
        name="Variational Ansatz Circuit",
        description="2-qubit parameterized Ry-CX-Rz variational circuit across parameter presets.",
        num_qubits=2,
        num_clbits=2,
        input_qubits=[0, 1],
        output_qubits=[0, 1],
        valid_inputs=["00", "01", "10", "11"],
        builder=_build_variational,
        expected_fn=_exp_variational,
        tags=["variational", "parameterized"],
    ),
}


def list_student_programs() -> list[StudentProgramSpec]:
    """Return all 10 student quantum program specifications."""
    return list(STUDENT_PROGRAMS.values())


def get_student_program(program_id: str) -> StudentProgramSpec:
    """Retrieve a student quantum program specification by ID."""
    key = program_id.strip().lower()
    if key not in STUDENT_PROGRAMS:
        raise ValueError(
            f"Unknown student program '{program_id}'. Available: {list(STUDENT_PROGRAMS.keys())}."
        )
    return STUDENT_PROGRAMS[key]
