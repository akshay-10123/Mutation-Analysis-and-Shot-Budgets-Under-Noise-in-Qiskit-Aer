"""Mutation testing execution engine combining generation, simulation, and oracle."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from qiskit import QuantumCircuit

from config_loader import load_config
from mutation_testing.mutant_generator import Mutant, MutantGenerator
from mutation_testing.mutation_analyzer import (
    MutantEvaluation,
    MutationSummary,
    analyze_mutants,
)


@dataclass
class MutationCampaignResult:
    """Complete result bundle for a mutation testing campaign."""

    circuit_name: str
    mutants: list[Mutant]
    evaluations: list[MutantEvaluation]
    summary: MutationSummary
    noise_model: str
    noise_probability: float
    shots: int
    seed: int


class MutationEngine:
    """High-level coordinator for generating mutants and running mutation analysis."""

    def __init__(self, seed: int | None = None) -> None:
        cfg = load_config()
        self.seed = int(seed if seed is not None else cfg.get("project", {}).get("random_seed", 42))
        self.generator = MutantGenerator(seed=self.seed)

    def run_campaign(
        self,
        original_circuit: QuantumCircuit,
        operators: Sequence[str] | None = None,
        num_mutants: int | None = None,
        shots: int | None = None,
        noise_model: str = "ideal",
        noise_probability: float = 0.0,
        alpha: float | None = None,
        seed: int | None = None,
        check_equivalence: bool = True,
        expected_distribution: dict[str, float] | None = None,
        correction_method: str = "none",
    ) -> MutationCampaignResult:
        """Generate mutants and evaluate all of them against the original circuit."""
        cfg = load_config()
        eff_shots = int(
            shots if shots is not None else cfg.get("simulation", {}).get("default_shots", 1000)
        )
        eff_seed = int(seed if seed is not None else self.seed)

        mutants = self.generator.generate_mutants(
            original_circuit=original_circuit,
            operators=operators,
            num_mutants=num_mutants,
            seed=eff_seed,
        )

        evaluations, summary = analyze_mutants(
            original_circuit=original_circuit,
            mutants=mutants,
            shots=eff_shots,
            noise_model=noise_model,
            noise_probability=noise_probability,
            alpha=alpha,
            seed=eff_seed,
            check_equivalence=check_equivalence,
            expected_distribution=expected_distribution,
            correction_method=correction_method,
        )

        return MutationCampaignResult(
            circuit_name=original_circuit.name or "unnamed",
            mutants=mutants,
            evaluations=evaluations,
            summary=summary,
            noise_model=noise_model,
            noise_probability=float(noise_probability),
            shots=eff_shots,
            seed=eff_seed,
        )
