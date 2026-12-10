"""Ideal (noiseless) Qiskit Aer simulator wrapper."""

from __future__ import annotations

import hashlib
import time
from dataclasses import asdict, dataclass
from typing import Any

from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

from test_generation.expected_results import normalize_counts

_IDEAL_BACKEND = AerSimulator()
_TRANSPILE_CACHE: dict[tuple[str, int], QuantumCircuit] = {}


def circuit_cache_key(circuit: QuantumCircuit) -> str:
    """Compute a lightweight deterministic structural key for transpilation caching."""
    parts = []
    for inst in circuit.data:
        q_idx = [circuit.find_bit(q).index for q in inst.qubits]
        c_idx = [circuit.find_bit(c).index for c in inst.clbits]
        raw_params = getattr(inst.operation, "params", [])
        p_strs = []
        for p in raw_params:
            if isinstance(p, QuantumCircuit):
                p_strs.append(circuit_cache_key(p))
            else:
                try:
                    p_strs.append(f"{float(p):.8f}")
                except (TypeError, ValueError):
                    p_strs.append(repr(p))
        parts.append(f"{inst.operation.name}:{q_idx}:{c_idx}:{p_strs}")
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


@dataclass
class SimulationResult:
    """Structured output of a Qiskit Aer circuit execution."""

    circuit_name: str
    shots: int
    counts: dict[str, int]
    probabilities: dict[str, float]
    execution_time_s: float
    noise_model: str
    noise_probability: float
    seed: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize simulation results to a dictionary."""
        return asdict(self)


def validate_circuit_for_simulation(circuit: QuantumCircuit, shots: int) -> None:
    """Ensure circuit and shot budget are valid before running AerSimulator."""
    if not isinstance(circuit, QuantumCircuit):
        raise TypeError("Expected a Qiskit QuantumCircuit instance.")
    if circuit.num_qubits < 1:
        raise ValueError("QuantumCircuit must contain at least 1 qubit.")
    if circuit.num_clbits < 1:
        raise ValueError("QuantumCircuit must contain at least 1 classical bit for measurement.")
    meas_count = sum(1 for inst in circuit.data if inst.operation.name == "measure")
    if meas_count == 0:
        raise ValueError("QuantumCircuit contains no measurement operations.")
    if int(shots) <= 0:
        raise ValueError(f"shots must be a positive integer, got {shots}.")


class IdealSimulator:
    """Executes quantum circuits on AerSimulator without injected noise."""

    def __init__(self, optimization_level: int = 0) -> None:
        self.optimization_level = int(optimization_level)

    def run(
        self,
        circuit: QuantumCircuit,
        shots: int = 1000,
        seed: int = 42,
    ) -> SimulationResult:
        """Execute a QuantumCircuit ideally and return counts, probabilities, and timing."""
        validate_circuit_for_simulation(circuit, shots)
        cache_key = (circuit_cache_key(circuit), self.optimization_level)
        compiled = _TRANSPILE_CACHE.get(cache_key)
        if compiled is None:
            compiled = transpile(
                circuit,
                backend=_IDEAL_BACKEND,
                optimization_level=self.optimization_level,
                seed_transpiler=42,
            )
            if len(_TRANSPILE_CACHE) < 512:
                _TRANSPILE_CACHE[cache_key] = compiled

        start = time.perf_counter()
        job = _IDEAL_BACKEND.run(compiled, shots=int(shots), seed_simulator=int(seed))
        result = job.result()
        elapsed = time.perf_counter() - start

        raw_counts = result.get_counts(0)
        cleaned_counts = {k.replace(" ", ""): int(v) for k, v in raw_counts.items()}
        probs = normalize_counts(cleaned_counts, num_bits=circuit.num_clbits)

        return SimulationResult(
            circuit_name=circuit.name or "unnamed_circuit",
            shots=int(shots),
            counts=cleaned_counts,
            probabilities=probs,
            execution_time_s=float(elapsed),
            noise_model="ideal",
            noise_probability=0.0,
            seed=int(seed),
        )
