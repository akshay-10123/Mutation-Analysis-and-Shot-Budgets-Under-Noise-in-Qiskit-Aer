"""Quito-inspired coverage evaluation, WOO/OPO oracles, and mutation comparison."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

import pandas as pd

from benchmarks.student_programs.programs import StudentProgramSpec
from mutation_testing.mutant_generator import Mutant, MutantGenerator
from mutation_testing.mutation_analyzer import verify_behavioral_equivalence
from simulation.simulation_runner import run_simulation
from test_generation.coverage.input_coverage import (
    compute_input_coverage,
    generate_input_coverage_suite,
)
from test_generation.coverage.input_output_coverage import (
    compute_input_output_coverage,
    extract_valid_io_pairs,
    generate_ioc_suite,
)
from test_generation.coverage.output_coverage import (
    compute_output_coverage,
    extract_valid_output_domain,
    generate_output_coverage_suite,
)
from test_generation.test_oracle import QuantumTestOracle

QUITO_COMPATIBILITY_LIMITATIONS = {
    "legacy_python": "3.9 (Anaconda)",
    "legacy_r_dependency": "Requires external R installation + rpy2 bridge (absent on current Windows Python 3.11 host).",
    "legacy_qiskit": "Uses deprecated qiskit.execute() and qiskit.Aer removed in Qiskit 1.0+/2.x.",
    "program_constraint": "Requires standalone file defining run(qc) plus manual .ini specification.",
    "modern_adaptation": (
        "Re-implements Quito's IC, OC, IOC coverage metrics, Wrong Output Oracle (WOO), and "
        "Output Probability Oracle (OPO) natively in Python/SciPy/Qiskit Aer 2.6.3 without R/rpy2."
    ),
}


@dataclass
class CoverageEvaluationResult:
    """Comparison outcome for a test generation strategy on a student program."""

    program_id: str
    strategy: str  # Baseline_Single | Random_Budget | Quito_IC | Quito_OC | Quito_IOC
    suite_inputs: list[str]
    num_inputs_tested: int
    shots_per_input: int
    total_shots_cost: int
    input_coverage: float
    output_coverage: float
    input_output_coverage: float
    mutants_evaluated: int
    mutants_killed: int
    equivalent_mutants: int
    mutation_score: float
    woo_kills: int
    opo_kills: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize coverage evaluation result."""
        d = asdict(self)
        d["suite_inputs"] = ",".join(self.suite_inputs)
        return d


def evaluate_suite_on_program(
    program: StudentProgramSpec,
    strategy: str,
    suite_inputs: Sequence[str],
    mutants_by_input: dict[str, list[Mutant]],
    equiv_map: dict[str, dict[str, bool]],
    shots_per_input: int = 500,
    noise_model: str = "ideal",
    noise_probability: float = 0.0,
    seed: int = 42,
) -> CoverageEvaluationResult:
    """Run a test suite (selected inputs) against program mutants using WOO + OPO oracles."""
    io_spec = program.full_io_specification()
    valid_outputs = extract_valid_output_domain(io_spec)
    valid_io_pairs = extract_valid_io_pairs(io_spec)
    oracle = QuantumTestOracle(alpha=0.05, seed=seed)

    observed_outputs: set[str] = set()
    observed_pairs: set[tuple[str, str]] = set()
    # Track mutant index across inputs (index i corresponds to i-th mutation pattern on program)
    first_inp = program.valid_inputs[0]
    num_mutants = len(mutants_by_input[first_inp])

    killed_flags = [False] * num_mutants
    equiv_flags = [True] * num_mutants
    woo_hits = 0
    opo_hits = 0

    for inp in suite_inputs:
        exp_dist = io_spec[inp]
        orig_qc = program.build(inp)
        orig_sim = run_simulation(
            orig_qc,
            shots=shots_per_input,
            noise_model=noise_model,
            noise_probability=noise_probability,
            seed=seed,
        )
        for bitstr, cnt in orig_sim.counts.items():
            if cnt > 0 and bitstr in valid_outputs:
                observed_outputs.add(bitstr)
            if cnt > 0 and (inp, bitstr) in valid_io_pairs:
                observed_pairs.add((inp, bitstr))

        for m_idx, mutant in enumerate(mutants_by_input[inp]):
            if not equiv_map[inp][mutant.mutant_id]:
                equiv_flags[m_idx] = False
            if killed_flags[m_idx]:
                continue
            mut_sim = run_simulation(
                mutant.circuit,
                shots=shots_per_input,
                noise_model=noise_model,
                noise_probability=noise_probability,
                seed=seed + m_idx + 1,
            )
            if noise_model == "ideal" or noise_probability == 0.0:
                res = oracle.evaluate_against_expected(mut_sim.counts, exp_dist, seed=seed + m_idx)
            else:
                res = oracle.compare_executions(orig_sim.counts, mut_sim.counts, seed=seed + m_idx)

            if not res.passed:
                killed_flags[m_idx] = True
                if res.test_name == "forbidden_outcome_check":
                    woo_hits += 1
                else:
                    opo_hits += 1

    ic = compute_input_coverage(suite_inputs, program.valid_inputs)
    oc = compute_output_coverage(observed_outputs, valid_outputs)
    ioc = compute_input_output_coverage(observed_pairs, valid_io_pairs)

    n_equiv = sum(1 for f in equiv_flags if f)
    n_killed = sum(1 for k, eq in zip(killed_flags, equiv_flags) if k and not eq)
    denom = num_mutants - n_equiv
    mut_score = (n_killed / float(denom) * 100.0) if denom > 0 else 0.0

    return CoverageEvaluationResult(
        program_id=program.program_id,
        strategy=strategy,
        suite_inputs=list(suite_inputs),
        num_inputs_tested=len(suite_inputs),
        shots_per_input=shots_per_input,
        total_shots_cost=len(suite_inputs) * shots_per_input,
        input_coverage=ic,
        output_coverage=oc,
        input_output_coverage=ioc,
        mutants_evaluated=num_mutants,
        mutants_killed=n_killed,
        equivalent_mutants=n_equiv,
        mutation_score=mut_score,
        woo_kills=woo_hits,
        opo_kills=opo_hits,
    )


def compare_coverage_vs_baseline(
    program: StudentProgramSpec,
    num_mutants: int = 8,
    shots_per_input: int = 500,
    noise_model: str = "ideal",
    noise_probability: float = 0.0,
    seed: int = 42,
) -> pd.DataFrame:
    """Compare Baseline single-input, OC, IC, and IOC coverage strategies on a program."""
    io_spec = program.full_io_specification()
    gen = MutantGenerator(seed=seed)

    # Generate aligned mutants per input using the same seed so mutant index i tests the same fault
    mutants_by_input: dict[str, list[Mutant]] = {}
    equiv_map: dict[str, dict[str, bool]] = {}
    for inp in program.valid_inputs:
        qc = program.build(inp)
        muts = gen.generate_mutants(qc, num_mutants=num_mutants, seed=seed)
        mutants_by_input[inp] = muts
        equiv_map[inp] = {
            m.mutant_id: verify_behavioral_equivalence(qc, m.circuit, seed=seed + idx)[0]
            for idx, m in enumerate(muts)
        }

    strategies: list[tuple[str, list[str]]] = [
        ("Baseline_Single", [program.valid_inputs[0]]),
        ("Quito_OC", generate_output_coverage_suite(io_spec)),
        ("Quito_IC", generate_input_coverage_suite(program.valid_inputs, seed=seed)),
        ("Quito_IOC", generate_ioc_suite(io_spec)),
    ]

    rows = []
    for strat_name, suite in strategies:
        res = evaluate_suite_on_program(
            program=program,
            strategy=strat_name,
            suite_inputs=suite,
            mutants_by_input=mutants_by_input,
            equiv_map=equiv_map,
            shots_per_input=shots_per_input,
            noise_model=noise_model,
            noise_probability=noise_probability,
            seed=seed,
        )
        rows.append(res.to_dict())

    return pd.DataFrame(rows)
