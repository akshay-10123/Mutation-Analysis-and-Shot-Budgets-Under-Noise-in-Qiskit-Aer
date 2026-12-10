"""Unified circuit loader and registry for the Quantum Testing Framework."""

from __future__ import annotations

from typing import Any

from qiskit import QuantumCircuit

from circuits import bell_state, ghz_state, quantum_teleportation
from config_loader import load_config


SUPPORTED_CIRCUITS = ("bell_state", "ghz_state", "quantum_teleportation")


def load_circuit(circuit_name: str, **kwargs: Any) -> QuantumCircuit:
    """Build and validate a quantum circuit by canonical name."""
    name = circuit_name.strip().lower()
    if name == "bell_state":
        return bell_state.build_bell_state(**kwargs)
    if name == "ghz_state":
        return ghz_state.build_ghz_state(**kwargs)
    if name == "quantum_teleportation":
        cfg = load_config().get("circuits", {}).get("teleportation", {})
        params = {
            "theta": kwargs.get("theta", cfg.get("default_theta", 1.0471975511965976)),
            "phi": kwargs.get("phi", cfg.get("default_phi", 0.5)),
            "lam": kwargs.get("lam", cfg.get("default_lam", 0.25)),
            "measurement_basis": kwargs.get("measurement_basis", "Z"),
            "measure": kwargs.get("measure", True),
        }
        return quantum_teleportation.build_quantum_teleportation(**params)
    raise ValueError(
        f"Unknown circuit '{circuit_name}'. Supported circuits: {SUPPORTED_CIRCUITS}."
    )


def get_circuit_metadata(circuit_name: str, **kwargs: Any) -> dict[str, Any]:
    """Return metadata including expected distribution for a named circuit."""
    name = circuit_name.strip().lower()
    if name == "bell_state":
        return bell_state.get_metadata()
    if name == "ghz_state":
        return ghz_state.get_metadata(num_qubits=kwargs.get("num_qubits", 3))
    if name == "quantum_teleportation":
        cfg = load_config().get("circuits", {}).get("teleportation", {})
        return quantum_teleportation.get_metadata(
            theta=kwargs.get("theta", cfg.get("default_theta", 1.0471975511965976)),
            phi=kwargs.get("phi", cfg.get("default_phi", 0.5)),
            lam=kwargs.get("lam", cfg.get("default_lam", 0.25)),
            measurement_basis=kwargs.get("measurement_basis", "Z"),
        )
    raise ValueError(
        f"Unknown circuit '{circuit_name}'. Supported circuits: {SUPPORTED_CIRCUITS}."
    )


def get_expected_distribution(circuit_name: str, **kwargs: Any) -> dict[str, float]:
    """Return the exact theoretical measurement probability distribution for a circuit."""
    return get_circuit_metadata(circuit_name, **kwargs)["expected_distribution"]


def get_circuit_diagram(circuit_name: str, **kwargs: Any) -> str:
    """Return an ASCII diagram of the specified circuit."""
    qc = load_circuit(circuit_name, **kwargs)
    return str(qc.draw(output="text"))


def list_circuits() -> list[dict[str, Any]]:
    """Return metadata summaries for all supported circuits."""
    return [get_circuit_metadata(name) for name in SUPPORTED_CIRCUITS]
