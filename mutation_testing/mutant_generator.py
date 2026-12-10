"""Reproducible mutant generation and structural validation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from qiskit import QuantumCircuit

from config_loader import get_logger, load_config
from mutation_testing.mutation_operators import (
    OPERATOR_REGISTRY,
    SUPPORTED_OPERATORS,
    MutationRecord,
)

logger = get_logger(__name__)


@dataclass
class Mutant:
    """Container pairing a mutated QuantumCircuit with its metadata record."""

    mutant_id: str
    circuit: QuantumCircuit
    record: MutationRecord


def validate_mutated_circuit(
    original: QuantumCircuit,
    mutated: QuantumCircuit,
) -> tuple[bool, str]:
    """Validate structural integrity of a mutated circuit relative to original."""
    if mutated.num_qubits != original.num_qubits:
        return (
            False,
            f"Qubit count mismatch: expected {original.num_qubits}, got {mutated.num_qubits}.",
        )
    if mutated.num_clbits != original.num_clbits:
        return (
            False,
            f"Classical bit mismatch: expected {original.num_clbits}, got {mutated.num_clbits}.",
        )
    orig_meas = sum(1 for inst in original.data if inst.operation.name == "measure")
    mut_meas = sum(1 for inst in mutated.data if inst.operation.name == "measure")
    if orig_meas != mut_meas:
        return (
            False,
            f"Measurement operation count altered: expected {orig_meas}, got {mut_meas}.",
        )
    for inst in mutated.data:
        for q in inst.qubits:
            q_idx = mutated.find_bit(q).index
            if q_idx < 0 or q_idx >= mutated.num_qubits:
                return (False, f"Invalid qubit reference {q_idx}.")
        if len(set(inst.qubits)) != len(inst.qubits):
            return (False, f"Duplicate qubit operand in gate {inst.operation.name}.")
    return (True, "")


def _format_param_sig(param: Any) -> str:
    """Serialize numeric or sub-circuit instruction parameters deterministically."""
    if isinstance(param, QuantumCircuit):
        return f"sub[{_circuit_fingerprint(param)}]"
    try:
        return f"{round(float(param), 8)}"
    except (TypeError, ValueError):
        return repr(param)


def _circuit_fingerprint(circuit: QuantumCircuit) -> str:
    """Create a deterministic structural signature to deduplicate identical mutants."""
    parts = []
    for inst in circuit.data:
        q_idx = [circuit.find_bit(q).index for q in inst.qubits]
        c_idx = [circuit.find_bit(c).index for c in inst.clbits]
        params = [_format_param_sig(p) for p in getattr(inst.operation, "params", [])]
        parts.append(f"{inst.operation.name}:{q_idx}:{c_idx}:{params}")
    joined = "|".join(parts)
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:12]


class MutantGenerator:
    """Generates unique, valid, reproducible mutants from a reference circuit."""

    def __init__(self, seed: int | None = None) -> None:
        cfg = load_config()
        default_seed = cfg.get("project", {}).get("random_seed", 42)
        self.seed = int(seed if seed is not None else default_seed)
        self.delta_options = list(
            cfg.get("mutation_testing", {}).get("parameter_delta_options", [0.3927, 0.7854, 1.5708])
        )
        self.max_attempts = int(
            cfg.get("mutation_testing", {}).get("max_generation_attempts", 200)
        )

    def generate_mutants(
        self,
        original_circuit: QuantumCircuit,
        operators: Sequence[str] | None = None,
        num_mutants: int | None = None,
        seed: int | None = None,
        deduplicate: bool = True,
    ) -> list[Mutant]:
        """Generate a reproducible list of valid Mutant instances."""
        cfg = load_config()
        mode = cfg.get("project", {}).get("mode", "quick")
        default_count = (
            cfg.get("mutation_testing", {}).get("quick_mutants_per_circuit", 12)
            if mode == "quick"
            else cfg.get("mutation_testing", {}).get("full_mutants_per_circuit", 30)
        )
        target_count = int(num_mutants if num_mutants is not None else default_count)
        if target_count <= 0:
            return []

        op_list = [op.strip().lower() for op in (operators or SUPPORTED_OPERATORS)]
        for op in op_list:
            if op not in OPERATOR_REGISTRY:
                raise ValueError(
                    f"Unsupported mutation operator '{op}'. Supported: {SUPPORTED_OPERATORS}."
                )

        eff_seed = int(seed if seed is not None else self.seed)
        rng = np.random.default_rng(eff_seed)
        circuit_name = original_circuit.name or "circuit"

        mutants: list[Mutant] = []
        seen_signatures: set[str] = set()
        if deduplicate:
            # Keep track of original signature only to avoid generating no-op duplicates
            # except when self-inverse operators explicitly yield equivalent code.
            orig_sig = _circuit_fingerprint(original_circuit)
        else:
            orig_sig = ""

        attempts = 0
        seq = 1
        while len(mutants) < target_count and attempts < self.max_attempts:
            op_name = op_list[attempts % len(op_list)]
            attempts += 1
            op_fn = OPERATOR_REGISTRY[op_name]
            temp_id = f"M_{circuit_name}_{op_name}_{seq:03d}"

            try:
                if op_name == "parameter_mutation":
                    mut_circ, rec = op_fn(
                        original_circuit.copy(),
                        rng,
                        temp_id,
                        delta_options=self.delta_options,
                    )
                else:
                    mut_circ, rec = op_fn(original_circuit.copy(), rng, temp_id)
            except ValueError as exc:
                logger.debug("Operator %s skipped on %s: %s", op_name, circuit_name, exc)
                continue

            is_valid, err_msg = validate_mutated_circuit(original_circuit, mut_circ)
            sig = _circuit_fingerprint(mut_circ)
            if deduplicate and sig in seen_signatures:
                continue
            if deduplicate and sig == orig_sig and op_name != "gate_inversion":
                continue

            unique_id = f"{temp_id}_{sig[:6]}"
            mut_circ.name = unique_id
            rec.mutant_id = unique_id
            rec.is_valid = is_valid
            rec.error_message = err_msg

            seen_signatures.add(sig)
            mutants.append(Mutant(mutant_id=unique_id, circuit=mut_circ, record=rec))
            seq += 1

        return mutants
