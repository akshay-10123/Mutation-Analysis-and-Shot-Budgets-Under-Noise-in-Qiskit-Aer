"""Noisy Qiskit Aer simulator wrapper supporting configurable error channels."""

from __future__ import annotations

import time

from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator

from simulation.ideal_simulator import (
    SimulationResult,
    circuit_cache_key,
    validate_circuit_for_simulation,
)
from simulation.noise_models import build_noise_model, validate_noise_parameters
from test_generation.expected_results import normalize_counts

_NOISY_BACKENDS: dict[tuple[str, float], AerSimulator] = {}
_NOISY_TRANSPILE_CACHE: dict[tuple[str, str, float, int], QuantumCircuit] = {}


class NoisySimulator:
    """Executes quantum circuits on AerSimulator with a configured NoiseModel."""

    def __init__(self, optimization_level: int = 0) -> None:
        self.optimization_level = int(optimization_level)

    def run(
        self,
        circuit: QuantumCircuit,
        noise_model: str = "depolarizing",
        noise_probability: float = 0.01,
        shots: int = 1000,
        seed: int = 42,
    ) -> SimulationResult:
        """Execute a QuantumCircuit under the specified noise model and probability."""
        validate_circuit_for_simulation(circuit, shots)
        norm_name, norm_prob = validate_noise_parameters(noise_model, noise_probability)

        backend_key = (norm_name, norm_prob)
        simulator = _NOISY_BACKENDS.get(backend_key)
        if simulator is None:
            aer_noise = build_noise_model(norm_name, norm_prob)
            simulator = (
                AerSimulator() if aer_noise is None else AerSimulator(noise_model=aer_noise)
            )
            if len(_NOISY_BACKENDS) < 64:
                _NOISY_BACKENDS[backend_key] = simulator

        t_key = (circuit_cache_key(circuit), norm_name, norm_prob, self.optimization_level)
        compiled = _NOISY_TRANSPILE_CACHE.get(t_key)
        if compiled is None:
            compiled = transpile(
                circuit,
                backend=simulator,
                optimization_level=self.optimization_level,
                seed_transpiler=42,
            )
            if len(_NOISY_TRANSPILE_CACHE) < 1024:
                _NOISY_TRANSPILE_CACHE[t_key] = compiled

        start = time.perf_counter()
        job = simulator.run(compiled, shots=int(shots), seed_simulator=int(seed))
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
            noise_model=norm_name,
            noise_probability=norm_prob,
            seed=int(seed),
        )
