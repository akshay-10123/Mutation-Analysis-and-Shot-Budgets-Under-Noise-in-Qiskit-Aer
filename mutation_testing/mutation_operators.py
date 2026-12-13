"""Quantum circuit mutation operators preserving structural validity."""

from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass
from typing import Any, Callable

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import CircuitInstruction
from qiskit.circuit.library import (
    CXGate,
    CYGate,
    CZGate,
    HGate,
    PhaseGate,
    RXGate,
    RYGate,
    RZGate,
    SdgGate,
    SGate,
    SwapGate,
    SXdgGate,
    SXGate,
    TdgGate,
    TGate,
    XGate,
    YGate,
    ZGate,
)

PROTECTED_OPS = frozenset({"measure", "barrier", "reset", "delay", "if_else", "for_loop", "while_loop"})

SINGLE_QUBIT_REPLACEMENTS: dict[str, list[Callable[[], Any]]] = {
    "h": [XGate, ZGate, YGate, SGate],
    "x": [ZGate, YGate, HGate],
    "y": [XGate, ZGate, HGate],
    "z": [XGate, YGate, HGate],
    "s": [SdgGate, ZGate, TGate, HGate],
    "sdg": [SGate, ZGate, TdgGate, HGate],
    "t": [TdgGate, SGate, ZGate],
    "tdg": [TGate, SdgGate, ZGate],
    "sx": [HGate, XGate, YGate],
}

TWO_QUBIT_REPLACEMENTS: dict[str, list[Callable[[], Any]]] = {
    "cx": [CZGate, CYGate, SwapGate],
    "cz": [CXGate, CYGate, SwapGate],
    "cy": [CXGate, CZGate, SwapGate],
    "swap": [CXGate, CZGate],
}

INSERTABLE_SINGLE_GATES: list[Callable[[], Any]] = [
    XGate,
    YGate,
    ZGate,
    HGate,
    SGate,
    TGate,
    lambda: RXGate(math.pi / 4),
    lambda: RYGate(math.pi / 4),
    lambda: RZGate(math.pi / 4),
]

PARAMETERIZED_GATE_NAMES = frozenset({"rx", "ry", "rz", "p", "u", "u1", "u2", "u3"})

SUPPORTED_OPERATORS = (
    "gate_deletion",
    "gate_replacement",
    "gate_insertion",
    "gate_inversion",
    "parameter_mutation",
    "cnot_mutation",
)


@dataclass
class MutationRecord:
    """Metadata describing a single applied quantum circuit mutation."""

    mutant_id: str
    circuit_name: str
    operator: str
    original_gate: str
    mutated_gate: str
    qubit_indices: list[int]
    instruction_index: int
    description: str
    is_valid: bool = True
    error_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize mutation record to dictionary."""
        return asdict(self)


def _qubit_indices_for_instruction(circuit: QuantumCircuit, inst: CircuitInstruction) -> list[int]:
    """Resolve integer qubit indices for a CircuitInstruction."""
    return [circuit.find_bit(q).index for q in inst.qubits]


def _mutable_instruction_indices(circuit: QuantumCircuit) -> list[int]:
    """Return indices of mutable unitary gate instructions (never measurements/control flow)."""
    indices: list[int] = []
    for idx, inst in enumerate(circuit.data):
        if inst.operation.name not in PROTECTED_OPS and len(inst.clbits) == 0:
            indices.append(idx)
    return indices


def _first_measurement_index(circuit: QuantumCircuit) -> int:
    """Return the index of the first measurement instruction or len(circuit.data)."""
    for idx, inst in enumerate(circuit.data):
        if inst.operation.name == "measure":
            return idx
    return len(circuit.data)


def _format_gate(op: Any) -> str:
    """Create a readable string representation of a gate and any numeric parameters."""
    params = getattr(op, "params", [])
    if params:
        formatted_items = []
        for p in params:
            try:
                formatted_items.append(f"{float(p):.4f}")
            except (TypeError, ValueError):
                formatted_items.append(type(p).__name__)
        return f"{op.name}({', '.join(formatted_items)})"
    return str(op.name)


def _rebuild_circuit_with_data(
    template: QuantumCircuit,
    new_data: list[CircuitInstruction],
    mutant_name: str,
) -> QuantumCircuit:
    """Construct a fresh QuantumCircuit preserving registers and modified instruction list."""
    mutated = QuantumCircuit(*template.qregs, *template.cregs, name=mutant_name)
    for inst in new_data:
        mutated.append(inst.operation, inst.qubits, inst.clbits)
    return mutated


def apply_gate_deletion(
    circuit: QuantumCircuit,
    rng: np.random.Generator,
    mutant_id: str,
) -> tuple[QuantumCircuit, MutationRecord]:
    """Operator 1: Delete one non-measurement gate from the circuit."""
    mutable = _mutable_instruction_indices(circuit)
    if not mutable:
        raise ValueError("No mutable gates available for gate_deletion.")

    target_idx = int(rng.choice(mutable))
    target_inst = circuit.data[target_idx]
    qubits = _qubit_indices_for_instruction(circuit, target_inst)
    orig_gate_str = _format_gate(target_inst.operation)

    new_data = [copy.deepcopy(inst) for i, inst in enumerate(circuit.data) if i != target_idx]
    mutated = _rebuild_circuit_with_data(circuit, new_data, mutant_id)

    record = MutationRecord(
        mutant_id=mutant_id,
        circuit_name=circuit.name or "unnamed",
        operator="gate_deletion",
        original_gate=orig_gate_str,
        mutated_gate="NONE",
        qubit_indices=qubits,
        instruction_index=target_idx,
        description=f"Deleted {orig_gate_str} on qubit(s) {qubits} at index {target_idx}.",
    )
    return mutated, record


def apply_gate_replacement(
    circuit: QuantumCircuit,
    rng: np.random.Generator,
    mutant_id: str,
) -> tuple[QuantumCircuit, MutationRecord]:
    """Operator 2: Replace a gate with another compatible gate of matching arity."""
    mutable = _mutable_instruction_indices(circuit)
    if not mutable:
        raise ValueError("No mutable gates available for gate_replacement.")

    rng.shuffle(mutable)
    for target_idx in mutable:
        target_inst = circuit.data[target_idx]
        op_name = target_inst.operation.name
        qubits = _qubit_indices_for_instruction(circuit, target_inst)

        replacement_op = None
        if len(qubits) == 1:
            if op_name in SINGLE_QUBIT_REPLACEMENTS:
                factories = SINGLE_QUBIT_REPLACEMENTS[op_name]
                factory = factories[int(rng.integers(0, len(factories)))]
                replacement_op = factory()
            elif op_name in {"rx", "ry", "rz", "p"}:
                angle = float(target_inst.operation.params[0]) if target_inst.operation.params else math.pi / 4
                choices = [g for g in ("rx", "ry", "rz", "p") if g != op_name]
                chosen = str(rng.choice(choices))
                mapping = {"rx": RXGate, "ry": RYGate, "rz": RZGate, "p": PhaseGate}
                replacement_op = mapping[chosen](angle)
            else:
                factories = [XGate, YGate, ZGate, HGate]
                replacement_op = factories[int(rng.integers(0, len(factories)))]()
        elif len(qubits) == 2 and op_name in TWO_QUBIT_REPLACEMENTS:
            factories = TWO_QUBIT_REPLACEMENTS[op_name]
            factory = factories[int(rng.integers(0, len(factories)))]
            replacement_op = factory()

        if replacement_op is None:
            continue

        new_data = [copy.deepcopy(inst) for inst in circuit.data]
        new_data[target_idx] = CircuitInstruction(
            replacement_op, target_inst.qubits, target_inst.clbits
        )
        mutated = _rebuild_circuit_with_data(circuit, new_data, mutant_id)
        orig_str = _format_gate(target_inst.operation)
        mut_str = _format_gate(replacement_op)

        record = MutationRecord(
            mutant_id=mutant_id,
            circuit_name=circuit.name or "unnamed",
            operator="gate_replacement",
            original_gate=orig_str,
            mutated_gate=mut_str,
            qubit_indices=qubits,
            instruction_index=target_idx,
            description=f"Replaced {orig_str} with {mut_str} on qubit(s) {qubits}.",
        )
        return mutated, record

    raise ValueError("No compatible gate found for gate_replacement.")


def apply_gate_insertion(
    circuit: QuantumCircuit,
    rng: np.random.Generator,
    mutant_id: str,
) -> tuple[QuantumCircuit, MutationRecord]:
    """Operator 3: Insert an additional quantum gate before final measurement."""
    first_meas = _first_measurement_index(circuit)
    insert_idx = int(rng.integers(0, max(1, first_meas + 1)))

    use_two_qubit = circuit.num_qubits >= 2 and float(rng.random()) < 0.25
    if use_two_qubit:
        q_pair = rng.choice(circuit.num_qubits, size=2, replace=False)
        q_indices = [int(q_pair[0]), int(q_pair[1])]
        gate_factory = [CXGate, CZGate][int(rng.integers(0, 2))]
        new_op = gate_factory()
        q_objs = [circuit.qubits[i] for i in q_indices]
    else:
        q_idx = int(rng.integers(0, circuit.num_qubits))
        q_indices = [q_idx]
        gate_factory = INSERTABLE_SINGLE_GATES[int(rng.integers(0, len(INSERTABLE_SINGLE_GATES)))]
        new_op = gate_factory()
        q_objs = [circuit.qubits[q_idx]]

    new_data = [copy.deepcopy(inst) for inst in circuit.data]
    new_data.insert(insert_idx, CircuitInstruction(new_op, q_objs, ()))
    mutated = _rebuild_circuit_with_data(circuit, new_data, mutant_id)
    mut_str = _format_gate(new_op)

    record = MutationRecord(
        mutant_id=mutant_id,
        circuit_name=circuit.name or "unnamed",
        operator="gate_insertion",
        original_gate="NONE",
        mutated_gate=mut_str,
        qubit_indices=q_indices,
        instruction_index=insert_idx,
        description=f"Inserted {mut_str} on qubit(s) {q_indices} at index {insert_idx}.",
    )
    return mutated, record


SELF_INVERSE_GATES = frozenset(
    {"h", "x", "y", "z", "id", "cx", "cz", "cy", "swap", "ecr", "ccx"}
)


def _invert_gate_operation(op: Any) -> Any | None:
    """Return a strictly distinct unitary inverse for non-self-inverse gates, else None.

    Explicitly supports S <-> Sdg, T <-> Tdg, SX <-> SXdg, RX(theta) -> RX(-theta),
    RY(theta) -> RY(-theta), RZ(theta) -> RZ(-theta), P(lam) -> P(-lam), and general
    non-Hermitian parametric gates. Never inverts self-inverse gates (H, X, Y, Z, CX, ...).
    """
    name = op.name.lower()
    if name in SELF_INVERSE_GATES:
        return None

    explicit_fixed: dict[str, Callable[[], Any]] = {
        "s": SdgGate,
        "sdg": SGate,
        "t": TdgGate,
        "tdg": TGate,
        "sx": SXdgGate,
        "sxdg": SXGate,
    }
    if name in explicit_fixed:
        return explicit_fixed[name]()

    params = [float(p) for p in getattr(op, "params", [])]
    if name in {"rx", "ry", "rz", "p"} and len(params) == 1:
        theta = params[0]
        if abs(theta) <= 1e-12:
            return None
        rot_map = {"rx": RXGate, "ry": RYGate, "rz": RZGate, "p": PhaseGate}
        return rot_map[name](-theta)

    inv_op = op.inverse()
    inv_params = [float(p) for p in getattr(inv_op, "params", [])]
    if inv_op.name.lower() == name and len(params) == len(inv_params):
        if all(abs(a - b) <= 1e-12 for a, b in zip(params, inv_params)):
            return None
    return inv_op


def apply_gate_inversion(
    circuit: QuantumCircuit,
    rng: np.random.Generator,
    mutant_id: str,
) -> tuple[QuantumCircuit, MutationRecord]:
    """Operator 4: Replace a non-self-inverse gate with its distinct unitary inverse."""
    mutable = _mutable_instruction_indices(circuit)
    if not mutable:
        raise ValueError("No mutable gates available for gate_inversion.")

    eligible: list[tuple[int, Any]] = []
    for idx in mutable:
        inv_op = _invert_gate_operation(circuit.data[idx].operation)
        if inv_op is not None:
            eligible.append((idx, inv_op))

    if not eligible:
        raise ValueError(
            f"Circuit '{circuit.name}' has no eligible non-self-inverse gates for gate_inversion."
        )

    target_idx, inv_op = eligible[int(rng.integers(0, len(eligible)))]
    target_inst = circuit.data[target_idx]
    qubits = _qubit_indices_for_instruction(circuit, target_inst)
    orig_op = target_inst.operation
    new_data = [copy.deepcopy(inst) for inst in circuit.data]
    new_data[target_idx] = CircuitInstruction(inv_op, target_inst.qubits, target_inst.clbits)
    mutated = _rebuild_circuit_with_data(circuit, new_data, mutant_id)

    orig_str = _format_gate(orig_op)
    inv_str = _format_gate(inv_op)

    record = MutationRecord(
        mutant_id=mutant_id,
        circuit_name=circuit.name or "unnamed",
        operator="gate_inversion",
        original_gate=orig_str,
        mutated_gate=inv_str,
        qubit_indices=qubits,
        instruction_index=target_idx,
        description=f"Inverted {orig_str} to {inv_str} on qubit(s) {qubits}.",
    )
    return mutated, record


def apply_parameter_mutation(
    circuit: QuantumCircuit,
    rng: np.random.Generator,
    mutant_id: str,
    delta_options: list[float] | None = None,
) -> tuple[QuantumCircuit, MutationRecord]:
    """Operator 5: Perturb rotation angle parameters of parameterized quantum gates."""
    deltas = delta_options or [math.pi / 8, math.pi / 4, math.pi / 2]
    mutable = _mutable_instruction_indices(circuit)
    param_indices = [
        idx
        for idx in mutable
        if circuit.data[idx].operation.name in PARAMETERIZED_GATE_NAMES
        and len(getattr(circuit.data[idx].operation, "params", [])) > 0
    ]
    if not param_indices:
        raise ValueError(
            f"Circuit '{circuit.name}' contains no parameterized rotation gates for parameter_mutation."
        )

    target_idx = int(rng.choice(param_indices))
    target_inst = circuit.data[target_idx]
    qubits = _qubit_indices_for_instruction(circuit, target_inst)

    orig_op = copy.deepcopy(target_inst.operation)
    mut_op = copy.deepcopy(target_inst.operation)
    params = [float(p) for p in mut_op.params]
    p_idx = int(rng.integers(0, len(params)))
    delta = float(rng.choice(deltas)) * float(rng.choice([-1.0, 1.0]))
    params[p_idx] = params[p_idx] + delta
    mut_op.params = params

    new_data = [copy.deepcopy(inst) for inst in circuit.data]
    new_data[target_idx] = CircuitInstruction(mut_op, target_inst.qubits, target_inst.clbits)
    mutated = _rebuild_circuit_with_data(circuit, new_data, mutant_id)

    orig_str = _format_gate(orig_op)
    mut_str = _format_gate(mut_op)

    record = MutationRecord(
        mutant_id=mutant_id,
        circuit_name=circuit.name or "unnamed",
        operator="parameter_mutation",
        original_gate=orig_str,
        mutated_gate=mut_str,
        qubit_indices=qubits,
        instruction_index=target_idx,
        description=(
            f"Perturbed parameter {p_idx} of {orig_str} by {delta:+.4f} rad -> {mut_str} on qubit(s) {qubits}."
        ),
    )
    return mutated, record


def apply_cnot_mutation(
    circuit: QuantumCircuit,
    rng: np.random.Generator,
    mutant_id: str,
) -> tuple[QuantumCircuit, MutationRecord]:
    """Operator 6: Modify the control or target qubit of an existing CNOT (CX) gate."""
    if circuit.num_qubits < 2:
        raise ValueError("cnot_mutation requires at least 2 qubits.")

    cx_indices = [
        idx for idx in _mutable_instruction_indices(circuit) if circuit.data[idx].operation.name == "cx"
    ]
    if not cx_indices:
        raise ValueError(f"Circuit '{circuit.name}' contains no CX gates for cnot_mutation.")

    target_idx = int(rng.choice(cx_indices))
    target_inst = circuit.data[target_idx]
    orig_ctrl, orig_targ = _qubit_indices_for_instruction(circuit, target_inst)

    candidate_pairs: list[tuple[int, int]] = [(orig_targ, orig_ctrl)]
    for q in range(circuit.num_qubits):
        if q != orig_ctrl and q != orig_targ:
            candidate_pairs.append((orig_ctrl, q))
            candidate_pairs.append((q, orig_targ))

    new_ctrl, new_targ = candidate_pairs[int(rng.integers(0, len(candidate_pairs)))]

    new_data = [copy.deepcopy(inst) for inst in circuit.data]
    new_data[target_idx] = CircuitInstruction(
        CXGate(),
        [circuit.qubits[new_ctrl], circuit.qubits[new_targ]],
        target_inst.clbits,
    )
    mutated = _rebuild_circuit_with_data(circuit, new_data, mutant_id)

    record = MutationRecord(
        mutant_id=mutant_id,
        circuit_name=circuit.name or "unnamed",
        operator="cnot_mutation",
        original_gate=f"cx({orig_ctrl}, {orig_targ})",
        mutated_gate=f"cx({new_ctrl}, {new_targ})",
        qubit_indices=[new_ctrl, new_targ],
        instruction_index=target_idx,
        description=(
            f"Mutated CNOT from (ctrl={orig_ctrl}, targ={orig_targ}) to (ctrl={new_ctrl}, targ={new_targ})."
        ),
    )
    return mutated, record


OPERATOR_REGISTRY: dict[str, Callable[..., tuple[QuantumCircuit, MutationRecord]]] = {
    "gate_deletion": apply_gate_deletion,
    "gate_replacement": apply_gate_replacement,
    "gate_insertion": apply_gate_insertion,
    "gate_inversion": apply_gate_inversion,
    "parameter_mutation": apply_parameter_mutation,
    "cnot_mutation": apply_cnot_mutation,
}
