"""Unified simulation runner dispatching ideal and noisy Qiskit Aer runs."""

from __future__ import annotations

from qiskit import QuantumCircuit

from config_loader import load_config
from simulation.ideal_simulator import IdealSimulator, SimulationResult
from simulation.noisy_simulator import NoisySimulator


def run_simulation(
    circuit: QuantumCircuit,
    shots: int | None = None,
    noise_model: str | None = None,
    noise_probability: float | None = None,
    seed: int | None = None,
) -> SimulationResult:
    """Execute a quantum circuit under ideal or noisy conditions using config defaults."""
    cfg = load_config()
    sim_cfg = cfg.get("simulation", {})
    default_seed = cfg.get("project", {}).get("random_seed", 42)

    eff_shots = int(shots if shots is not None else sim_cfg.get("default_shots", 1000))
    eff_noise = str(
        noise_model if noise_model is not None else sim_cfg.get("default_noise_model", "ideal")
    ).strip().lower()
    eff_prob = float(
        noise_probability
        if noise_probability is not None
        else sim_cfg.get("default_noise_probability", 0.01)
    )
    eff_seed = int(seed if seed is not None else default_seed)
    opt_level = int(sim_cfg.get("optimization_level", 0))

    if eff_noise == "ideal" or eff_prob == 0.0:
        return IdealSimulator(optimization_level=opt_level).run(
            circuit=circuit,
            shots=eff_shots,
            seed=eff_seed,
        )

    return NoisySimulator(optimization_level=opt_level).run(
        circuit=circuit,
        noise_model=eff_noise,
        noise_probability=eff_prob,
        shots=eff_shots,
        seed=eff_seed,
    )
