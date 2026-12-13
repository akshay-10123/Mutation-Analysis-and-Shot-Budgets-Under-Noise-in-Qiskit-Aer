"""Side-by-side empirical comparison between Muskit adapter and custom MutationEngine."""

from __future__ import annotations

import time
from typing import Any

import pandas as pd
from qiskit import QuantumCircuit

from mutation_testing.muskit_adapter import MuskitAdapter, check_muskit_compatibility
from mutation_testing.mutation_analyzer import analyze_mutants
from mutation_testing.mutation_engine import MutationEngine
from mutation_testing.mutation_operators import SUPPORTED_OPERATORS


def compare_muskit_vs_custom(
    circuit: QuantumCircuit,
    expected_distribution: dict[str, float] | None = None,
    num_mutants: int = 12,
    shots: int = 1000,
    noise_model: str = "ideal",
    noise_probability: float = 0.0,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run both MuskitAdapter and custom MutationEngine on the same circuit and compare."""
    circuit_name = circuit.name or "circuit"
    compat = check_muskit_compatibility()

    # 1. Muskit Adapter (legacy semantics: 3 ops, no equivalence subtraction in raw Muskit)
    t0 = time.perf_counter()
    muskit = MuskitAdapter(seed=seed)
    m_mutants = muskit.generate_mutants(circuit, max_mutants=num_mutants, seed=seed)
    m_evals, m_summary_no_eq = analyze_mutants(
        original_circuit=circuit,
        mutants=m_mutants,
        shots=shots,
        noise_model=noise_model,
        noise_probability=noise_probability,
        seed=seed,
        check_equivalence=False,  # Legacy Muskit reports raw kill rate without equivalence filtering
        expected_distribution=expected_distribution,
    )
    m_time = time.perf_counter() - t0

    # Also measure true equivalence on Muskit's mutants for fair scientific analysis
    _, m_summary_with_eq = analyze_mutants(
        original_circuit=circuit,
        mutants=m_mutants,
        shots=shots,
        noise_model=noise_model,
        noise_probability=noise_probability,
        seed=seed,
        check_equivalence=True,
        expected_distribution=expected_distribution,
    )

    # 2. Custom MutationEngine (6 operators + deduplication + Statevector/high-shot equivalence)
    t1 = time.perf_counter()
    custom = MutationEngine(seed=seed)
    c_camp = custom.run_campaign(
        original_circuit=circuit,
        operators=SUPPORTED_OPERATORS,
        num_mutants=num_mutants,
        shots=shots,
        noise_model=noise_model,
        noise_probability=noise_probability,
        seed=seed,
        check_equivalence=True,
        expected_distribution=expected_distribution,
    )
    c_time = time.perf_counter() - t1

    comparison_df = pd.DataFrame(
        [
            {
                "circuit_name": circuit_name,
                "framework": "Muskit (Adapter - Raw Legacy)",
                "num_operators": 3,
                "operators": "Add, Remove, Replace",
                "mutants_generated": m_summary_no_eq.total_mutants,
                "valid_mutants": m_summary_no_eq.valid_mutants,
                "killed_mutants": m_summary_no_eq.killed_mutants,
                "survived_mutants": m_summary_no_eq.survived_mutants,
                "equivalent_mutants": 0,
                "mutation_score": m_summary_no_eq.mutation_score,
                "true_equivalent_hidden": m_summary_with_eq.equivalent_mutants,
                "equiv_adjusted_score": m_summary_with_eq.mutation_score,
                "statistical_oracle": "Chi-square / Monte Carlo TVD (via adapter)",
                "equivalence_handling": "None in legacy Muskit (inflates denominator)",
                "execution_time_s": m_time,
            },
            {
                "circuit_name": circuit_name,
                "framework": "Custom Quantum Testing Framework",
                "num_operators": 6,
                "operators": ", ".join(SUPPORTED_OPERATORS),
                "mutants_generated": c_camp.summary.total_mutants,
                "valid_mutants": c_camp.summary.valid_mutants,
                "killed_mutants": c_camp.summary.killed_mutants,
                "survived_mutants": c_camp.summary.survived_mutants,
                "equivalent_mutants": c_camp.summary.equivalent_mutants,
                "mutation_score": c_camp.summary.mutation_score,
                "true_equivalent_hidden": 0,
                "equiv_adjusted_score": c_camp.summary.mutation_score,
                "statistical_oracle": "Chi-square + MC TVD + Multiple-Testing Correction",
                "equivalence_handling": "Statevector / 20k-shot ideal check + no self-inverse clones",
                "execution_time_s": c_time,
            },
        ]
    )

    details = {
        "compatibility": compat.to_dict(),
        "muskit_evals": [e.to_dict() for e in m_evals],
        "custom_evals": [e.to_dict() for e in c_camp.evaluations],
    }
    return comparison_df, details
