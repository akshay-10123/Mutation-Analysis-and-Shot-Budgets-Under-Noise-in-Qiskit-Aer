"""Automated test case and test suite generation for quantum circuits."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from qiskit import QuantumCircuit

from circuits.circuit_loader import (
    SUPPORTED_CIRCUITS,
    get_expected_distribution,
    load_circuit,
)
from config_loader import load_config


@dataclass
class QuantumTestCase:
    """Represents a concrete test configuration for a quantum circuit."""

    test_id: str
    circuit_name: str
    circuit_kwargs: dict[str, Any]
    expected_distribution: dict[str, float]
    alpha: float
    tvd_threshold: float
    description: str
    tags: list[str] = field(default_factory=list)

    def build_circuit(self) -> QuantumCircuit:
        """Instantiate the QuantumCircuit for this test case."""
        return load_circuit(self.circuit_name, **self.circuit_kwargs)


def generate_test_configurations(
    circuit_name: str | None = None,
    alpha: float | None = None,
    tvd_threshold: float | None = None,
) -> list[QuantumTestCase]:
    """Generate structured test configurations for one or all supported circuits."""
    cfg = load_config()
    oracle_cfg = cfg.get("test_oracle", {})
    eff_alpha = float(alpha if alpha is not None else oracle_cfg.get("significance_level", 0.05))
    eff_tvd = float(
        tvd_threshold if tvd_threshold is not None else oracle_cfg.get("tvd_threshold", 0.08)
    )

    targets = [circuit_name] if circuit_name is not None else list(SUPPORTED_CIRCUITS)
    cases: list[QuantumTestCase] = []

    for name in targets:
        norm_name = name.strip().lower()
        if norm_name == "bell_state":
            cases.append(
                QuantumTestCase(
                    test_id="bell_state_z_default",
                    circuit_name="bell_state",
                    circuit_kwargs={},
                    expected_distribution=get_expected_distribution("bell_state"),
                    alpha=eff_alpha,
                    tvd_threshold=eff_tvd,
                    description="Verify Bell state (|00> + |11>)/sqrt(2) computational-basis distribution.",
                    tags=["entanglement", "2-qubit", "z-basis"],
                )
            )
        elif norm_name == "ghz_state":
            cases.append(
                QuantumTestCase(
                    test_id="ghz_state_3q_default",
                    circuit_name="ghz_state",
                    circuit_kwargs={"num_qubits": 3},
                    expected_distribution=get_expected_distribution("ghz_state", num_qubits=3),
                    alpha=eff_alpha,
                    tvd_threshold=eff_tvd,
                    description="Verify 3-qubit GHZ state (|000> + |111>)/sqrt(2) distribution.",
                    tags=["entanglement", "3-qubit", "z-basis"],
                )
            )
        elif norm_name == "quantum_teleportation":
            tel_cfg = cfg.get("circuits", {}).get("teleportation", {})
            theta = float(tel_cfg.get("default_theta", 1.0471975511965976))
            phi = float(tel_cfg.get("default_phi", 0.5))
            lam = float(tel_cfg.get("default_lam", 0.25))

            for basis, desc in (
                ("Z", "Standard computational Z-basis teleportation verification."),
                ("X", "Phase-sensitive X-basis teleportation verification."),
                ("INVERSE", "Uncomputation inverse-basis teleportation fidelity test."),
            ):
                kwargs = {
                    "theta": theta,
                    "phi": phi,
                    "lam": lam,
                    "measurement_basis": basis,
                }
                cases.append(
                    QuantumTestCase(
                        test_id=f"quantum_teleportation_{basis.lower()}",
                        circuit_name="quantum_teleportation",
                        circuit_kwargs=kwargs,
                        expected_distribution=get_expected_distribution(
                            "quantum_teleportation", **kwargs
                        ),
                        alpha=eff_alpha,
                        tvd_threshold=eff_tvd,
                        description=desc,
                        tags=["teleportation", "3-qubit", f"{basis.lower()}-basis"],
                    )
                )
        else:
            raise ValueError(f"Unsupported circuit '{name}' for test generation.")

    return cases
