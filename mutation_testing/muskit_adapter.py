"""Adapter implementing Muskit-style gate mutation on modern Qiskit 2.x circuits."""

from __future__ import annotations

import copy
import math
from dataclasses import asdict, dataclass
from typing import Any, Sequence

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import CircuitInstruction
from qiskit.circuit.library import (
    CXGate,
    CZGate,
    HGate,
    IGate,
    PhaseGate,
    RXGate,
    RYGate,
    RZGate,
    SGate,
    SwapGate,
    SXGate,
    TGate,
    XGate,
    YGate,
    ZGate,
)

from mutation_testing.mutant_generator import Mutant, validate_mutated_circuit
from mutation_testing.mutation_operators import MutationRecord, PROTECTED_OPS, _format_gate
from reproducibility.environment_manager import capture_environment_info

MUSKIT_ONE_QUBIT_GATES: dict[str, Any] = {
    "x": XGate,
    "h": HGate,
    "p": lambda: PhaseGate(math.pi / 4),
    "t": TGate,
    "s": SGate,
    "z": ZGate,
    "y": YGate,
    "id": IGate,
    "rx": lambda: RXGate(math.pi / 4),
    "ry": lambda: RYGate(math.pi / 4),
    "rz": lambda: RZGate(math.pi / 4),
    "sx": SXGate,
}

MUSKIT_TWO_QUBIT_GATES: dict[str, Any] = {
    "cx": CXGate,
    "cz": CZGate,
    "swap": SwapGate,
}


@dataclass
class MuskitCompatibilityReport:
    """Documents legacy Simula-COMPLEX/muskit vs. modern Qiskit 2.x compatibility."""

    legacy_python: str
    legacy_qiskit: str
    legacy_dependencies: dict[str, str]
    current_python: str
    current_qiskit: str
    native_execution_supported: bool
    breaking_incompatibilities: list[str]
    adapter_strategy: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to dictionary."""
        return asdict(self)


def check_muskit_compatibility() -> MuskitCompatibilityReport:
    """Assess compatibility of legacy Simula-COMPLEX/muskit against the live environment."""
    env = capture_environment_info()
    return MuskitCompatibilityReport(
        legacy_python="3.8.10",
        legacy_qiskit="0.26.2 (terra 0.17.4, aer 0.8.2, aqua 0.9.1, ignis 0.6.0)",
        legacy_dependencies={
            "qiskit": "0.26.2",
            "qiskit-terra": "0.17.4",
            "qiskit-aer": "0.8.2",
            "qiskit-aqua": "0.9.1",
            "qiskit-ignis": "0.6.0",
            "pysimplegui": "4.43.0",
        },
        current_python=str(env["python_version"]),
        current_qiskit=str(env["packages"].get("qiskit", "unknown")),
        native_execution_supported=False,
        breaking_incompatibilities=[
            "qiskit.execute() and qiskit.Aer removed in Qiskit 1.0+/2.x.",
            "qiskit-aqua and qiskit-ignis deprecated and removed.",
            "Legacy Muskit uses sequential source-file text rewriting (fails on functions/if_test blocks).",
            "Legacy windows.yml pins Python 3.8.10 + numpy==1.20.1, incompatible with Python 3.11 / Qiskit 2.6.3.",
        ],
        adapter_strategy=(
            "Modern AST/QuantumCircuit adapter re-implementing Muskit's Add, Remove, and Replace "
            "gate operators and selection criteria over Qiskit 2.x QuantumCircuit objects while "
            "preserving Muskit's operator semantics (no equivalence filtering, no parameter/CNOT/inversion ops)."
        ),
    )


class MuskitAdapter:
    """Re-implements Muskit's Add/Remove/Replace mutation operators on Qiskit 2.x circuits."""

    SUPPORTED_OPERATORS = ("Add", "Remove", "Replace")

    def __init__(self, seed: int = 42) -> None:
        self.seed = int(seed)

    def generate_mutants(
        self,
        original_circuit: QuantumCircuit,
        operators: Sequence[str] | None = None,
        gate_types: Sequence[str] = ("OneQubit", "ManyQubit"),
        max_mutants: int = 12,
        seed: int | None = None,
    ) -> list[Mutant]:
        """Generate mutants following Muskit's Add, Remove, Replace selection criteria.

        Unlike our custom MutationEngine, Muskit does NOT include gate_inversion,
        parameter_mutation, or cnot_mutation, and does NOT deduplicate no-op or
        equivalent mutations (e.g., inserting Identity 'id').
        """
        eff_seed = int(self.seed if seed is None else seed)
        rng = np.random.default_rng(eff_seed)
        op_list = list(operators or self.SUPPORTED_OPERATORS)

        mutable_indices = [
            idx
            for idx, inst in enumerate(original_circuit.data)
            if inst.operation.name not in PROTECTED_OPS and len(inst.clbits) == 0
        ]
        first_meas = next(
            (i for i, inst in enumerate(original_circuit.data) if inst.operation.name == "measure"),
            len(original_circuit.data),
        )

        mutants: list[Mutant] = []
        seq = 1
        attempts = 0
        circuit_name = original_circuit.name or "circuit"

        while len(mutants) < int(max_mutants) and attempts < int(max_mutants) * 15:
            op_name = op_list[attempts % len(op_list)]
            attempts += 1
            mut_id = f"MUSKIT_{circuit_name}_{op_name}_{seq:03d}"

            if op_name == "Add":
                insert_idx = int(rng.integers(0, max(1, first_meas + 1)))
                use_2q = (
                    "ManyQubit" in gate_types
                    and original_circuit.num_qubits >= 2
                    and ("OneQubit" not in gate_types or float(rng.random()) < 0.25)
                )
                if use_2q:
                    g_name = str(rng.choice(list(MUSKIT_TWO_QUBIT_GATES.keys())))
                    new_op = MUSKIT_TWO_QUBIT_GATES[g_name]()
                    q_pair = [int(q) for q in rng.choice(original_circuit.num_qubits, size=2, replace=False)]
                    q_objs = [original_circuit.qubits[i] for i in q_pair]
                else:
                    g_name = str(rng.choice(list(MUSKIT_ONE_QUBIT_GATES.keys())))
                    new_op = MUSKIT_ONE_QUBIT_GATES[g_name]()
                    q_pair = [int(rng.integers(0, original_circuit.num_qubits))]
                    q_objs = [original_circuit.qubits[q_pair[0]]]

                new_data = [copy.deepcopy(inst) for inst in original_circuit.data]
                new_data.insert(insert_idx, CircuitInstruction(new_op, q_objs, ()))
                orig_g, mut_g, tidx = "NONE", _format_gate(new_op), insert_idx

            elif op_name == "Remove":
                if not mutable_indices:
                    continue
                tidx = int(rng.choice(mutable_indices))
                target_inst = original_circuit.data[tidx]
                q_pair = [original_circuit.find_bit(q).index for q in target_inst.qubits]
                new_data = [
                    copy.deepcopy(inst) for i, inst in enumerate(original_circuit.data) if i != tidx
                ]
                orig_g, mut_g = _format_gate(target_inst.operation), "NONE"

            elif op_name == "Replace":
                if not mutable_indices:
                    continue
                tidx = int(rng.choice(mutable_indices))
                target_inst = original_circuit.data[tidx]
                q_pair = [original_circuit.find_bit(q).index for q in target_inst.qubits]
                if len(q_pair) == 1:
                    choices = [k for k in MUSKIT_ONE_QUBIT_GATES if k != target_inst.operation.name]
                    g_name = str(rng.choice(choices))
                    rep_op = MUSKIT_ONE_QUBIT_GATES[g_name]()
                elif len(q_pair) == 2:
                    choices = [k for k in MUSKIT_TWO_QUBIT_GATES if k != target_inst.operation.name]
                    g_name = str(rng.choice(choices))
                    rep_op = MUSKIT_TWO_QUBIT_GATES[g_name]()
                else:
                    continue
                new_data = [copy.deepcopy(inst) for inst in original_circuit.data]
                new_data[tidx] = CircuitInstruction(rep_op, target_inst.qubits, target_inst.clbits)
                orig_g, mut_g = _format_gate(target_inst.operation), _format_gate(rep_op)
            else:
                raise ValueError(f"Unsupported Muskit operator '{op_name}'.")

            mut_circ = QuantumCircuit(*original_circuit.qregs, *original_circuit.cregs, name=mut_id)
            for inst in new_data:
                mut_circ.append(inst.operation, inst.qubits, inst.clbits)

            is_valid, err = validate_mutated_circuit(original_circuit, mut_circ)
            rec = MutationRecord(
                mutant_id=mut_id,
                circuit_name=circuit_name,
                operator=f"muskit_{op_name.lower()}",
                original_gate=orig_g,
                mutated_gate=mut_g,
                qubit_indices=q_pair,
                instruction_index=tidx,
                description=f"Muskit {op_name}: {orig_g} -> {mut_g} on {q_pair}",
                is_valid=is_valid,
                error_message=err,
            )
            mutants.append(Mutant(mutant_id=mut_id, circuit=mut_circ, record=rec))
            seq += 1

        return mutants
