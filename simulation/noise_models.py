"""Realistic quantum noise model builders and physical descriptions for Qiskit Aer."""

from __future__ import annotations

from typing import Any

from qiskit_aer.noise import (
    NoiseModel,
    ReadoutError,
    amplitude_damping_error,
    depolarizing_error,
    phase_damping_error,
)

SUPPORTED_NOISE_MODELS = (
    "ideal",
    "depolarizing",
    "amplitude_damping",
    "phase_damping",
    "readout_error",
)

SINGLE_QUBIT_GATES = [
    "id",
    "x",
    "y",
    "z",
    "h",
    "s",
    "sdg",
    "t",
    "tdg",
    "sx",
    "rx",
    "ry",
    "rz",
    "p",
    "u",
    "u1",
    "u2",
    "u3",
]

TWO_QUBIT_GATES = ["cx", "cz", "cy", "swap", "ecr"]

NOISE_INTERPRETATIONS: dict[str, dict[str, str]] = {
    "ideal": {
        "display_name": "Ideal (Noiseless)",
        "parameter_meaning": "No noise applied (noise probability = 0.0).",
        "physical_interpretation": "Perfect unitary gates and ideal projective measurement.",
    },
    "depolarizing": {
        "display_name": "Depolarizing Channel",
        "parameter_meaning": "p in [0, 1]: probability of replacing a gate output with the maximally mixed state.",
        "physical_interpretation": (
            "Models isotropic coherent/incoherent gate control errors where a qubit state "
            "experiences random Pauli X, Y, or Z errors with equal probability."
        ),
    },
    "amplitude_damping": {
        "display_name": "Amplitude Damping (T1 Relaxation)",
        "parameter_meaning": "gamma in [0, 1]: probability of energy relaxation |1> -> |0> per gate.",
        "physical_interpretation": (
            "Models spontaneous emission and thermal relaxation toward the ground state |0>, "
            "characterized physically by the qubit T1 relaxation time."
        ),
    },
    "phase_damping": {
        "display_name": "Phase Damping (T2 Dephasing)",
        "parameter_meaning": "lambda in [0, 1]: probability of phase coherence loss per gate.",
        "physical_interpretation": (
            "Models pure dephasing (loss of off-diagonal density matrix coherence) without "
            "population relaxation, driven by environmental frequency fluctuations."
        ),
    },
    "readout_error": {
        "display_name": "Symmetric Readout Error",
        "parameter_meaning": "p in [0, 1]: probability of classical bit-flip during measurement (0<->1).",
        "physical_interpretation": (
            "Models SPAM / measurement misclassification where |0> is recorded as 1 or |1> is "
            "recorded as 0 with probability p."
        ),
    },
}


def validate_noise_parameters(noise_model: str, probability: float) -> tuple[str, float]:
    """Validate noise model identifier and probability bounds."""
    name = noise_model.strip().lower()
    if name not in SUPPORTED_NOISE_MODELS:
        raise ValueError(
            f"Unsupported noise model '{noise_model}'. Choose from {SUPPORTED_NOISE_MODELS}."
        )
    prob = float(probability)
    if not (0.0 <= prob <= 1.0):
        raise ValueError(
            f"Noise probability must be in [0.0, 1.0], got {probability}."
        )
    return name, prob


def build_noise_model(noise_model: str, probability: float) -> NoiseModel | None:
    """Construct a Qiskit Aer NoiseModel without duplicate error attachment.

    Single-qubit and two-qubit gate sets are strictly disjoint so no gate
    receives multiple overlapping quantum error channels.
    """
    name, prob = validate_noise_parameters(noise_model, probability)
    if name == "ideal" or prob == 0.0:
        return None

    nm = NoiseModel()
    if name == "depolarizing":
        err_1q = depolarizing_error(prob, 1)
        err_2q = depolarizing_error(prob, 2)
        nm.add_all_qubit_quantum_error(err_1q, SINGLE_QUBIT_GATES)
        nm.add_all_qubit_quantum_error(err_2q, TWO_QUBIT_GATES)
    elif name == "amplitude_damping":
        err_1q = amplitude_damping_error(prob)
        err_2q = err_1q.tensor(err_1q)
        nm.add_all_qubit_quantum_error(err_1q, SINGLE_QUBIT_GATES)
        nm.add_all_qubit_quantum_error(err_2q, TWO_QUBIT_GATES)
    elif name == "phase_damping":
        err_1q = phase_damping_error(prob)
        err_2q = err_1q.tensor(err_1q)
        nm.add_all_qubit_quantum_error(err_1q, SINGLE_QUBIT_GATES)
        nm.add_all_qubit_quantum_error(err_2q, TWO_QUBIT_GATES)
    elif name == "readout_error":
        ro_matrix = [[1.0 - prob, prob], [prob, 1.0 - prob]]
        nm.add_all_qubit_readout_error(ReadoutError(ro_matrix))

    return nm


def get_noise_model_info(noise_model: str) -> dict[str, Any]:
    """Return physical interpretation and metadata for a noise model."""
    name = noise_model.strip().lower()
    if name not in NOISE_INTERPRETATIONS:
        raise ValueError(f"Unsupported noise model '{noise_model}'.")
    return {"name": name, **NOISE_INTERPRETATIONS[name]}
