"""Mutation evaluation, equivalence verification, and mutation score computation."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from config_loader import get_logger, load_config
from mutation_testing.mutant_generator import Mutant
from simulation.ideal_simulator import SimulationResult
from simulation.simulation_runner import run_simulation
from test_generation.expected_results import normalize_counts
from test_generation.test_oracle import (
    OracleResult,
    QuantumTestOracle,
    compute_total_variation_distance,
)

logger = get_logger(__name__)

CLASSIFICATIONS = ("KILLED", "SURVIVED", "INVALID", "EQUIVALENT")


@dataclass
class MutantEvaluation:
    """Execution and oracle evaluation record for a single mutant."""

    mutant_id: str
    circuit_name: str
    operator: str
    original_gate: str
    mutated_gate: str
    qubit_indices: list[int]
    classification: str  # KILLED, SURVIVED, INVALID, EQUIVALENT
    shots: int
    noise_model: str
    noise_probability: float
    tvd: float
    p_value: float
    test_name: str
    execution_time_s: float
    equivalence_method: str
    explanation: str
    original_probabilities: dict[str, float]
    mutant_probabilities: dict[str, float]
    raw_p_value: float | None = None
    adjusted_p_value: float | None = None
    correction_method: str = "none"
    oracle_result: OracleResult | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert evaluation record to a flat-friendly dictionary."""
        data = asdict(self)
        data.pop("oracle_result", None)
        return data


@dataclass
class MutationSummary:
    """Aggregate mutation testing counts and mutation score."""

    circuit_name: str
    total_mutants: int
    valid_mutants: int
    killed_mutants: int
    survived_mutants: int
    invalid_mutants: int
    equivalent_mutants: int
    mutation_score: float
    operator_breakdown: dict[str, dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        """Convert summary to a dictionary."""
        return asdict(self)


def compute_mutation_score(
    killed_mutants: int,
    valid_mutants: int,
    equivalent_mutants: int,
) -> float:
    """Compute Mutation Score = (Killed / (Valid - Confirmed Equivalent)) * 100."""
    denominator = valid_mutants - equivalent_mutants
    if denominator <= 0:
        return 0.0
    return float((killed_mutants / float(denominator)) * 100.0)


def _strip_measurements_if_unitary(circuit: QuantumCircuit) -> QuantumCircuit | None:
    """Return a measurement-free copy if circuit has no mid-circuit measurements/control flow."""
    has_control_flow = any(inst.operation.name == "if_else" for inst in circuit.data)
    if has_control_flow:
        return None
    # Check if any unitary gate appears after a measurement
    seen_measure = False
    clean = QuantumCircuit(*circuit.qregs, name=f"{circuit.name}_sv")
    for inst in circuit.data:
        if inst.operation.name == "measure":
            seen_measure = True
        elif inst.operation.name == "barrier":
            continue
        else:
            if seen_measure:
                return None
            q_indices = [circuit.find_bit(q).index for q in inst.qubits]
            clean.append(inst.operation, [clean.qubits[i] for i in q_indices])
    return clean


def verify_behavioral_equivalence(
    original_circuit: QuantumCircuit,
    mutant_circuit: QuantumCircuit,
    seed: int = 42,
) -> tuple[bool, str]:
    """Establish whether a surviving mutant is behaviorally equivalent under the observable.

    Uses exact Statevector measurement distribution comparison when circuits are unitary
    before measurement, and falls back to high-shot noiseless Aer simulation for
    dynamic circuits (e.g., feed-forward teleportation). Never blindly marks all
    surviving mutants as equivalent.
    """
    orig_unitary = _strip_measurements_if_unitary(original_circuit)
    mut_unitary = _strip_measurements_if_unitary(mutant_circuit)

    if orig_unitary is not None and mut_unitary is not None:
        try:
            sv_orig = Statevector.from_instruction(orig_unitary)
            sv_mut = Statevector.from_instruction(mut_unitary)
            p_orig = sv_orig.probabilities_dict()
            p_mut = sv_mut.probabilities_dict()
            tvd = compute_total_variation_distance(p_orig, p_mut)
            if tvd <= 1e-9:
                return (True, "exact_statevector")
            return (False, "exact_statevector_non_equivalent")
        except Exception as exc:  # pragma: no cover - defensive fallback
            logger.debug("Statevector equivalence check fell back to simulation: %s", exc)

    cfg = load_config().get("mutation_testing", {})
    eq_shots = int(cfg.get("equivalence_check_shots", 20000))
    eq_tol = float(cfg.get("equivalence_tvd_tolerance", 0.01))

    res_orig = run_simulation(original_circuit, shots=eq_shots, noise_model="ideal", seed=seed)
    res_mut = run_simulation(mutant_circuit, shots=eq_shots, noise_model="ideal", seed=seed + 1)
    tvd = compute_total_variation_distance(res_orig.probabilities, res_mut.probabilities)
    oracle = QuantumTestOracle(alpha=0.10, seed=seed)
    cmp_res = oracle.compare_executions(res_orig.counts, res_mut.counts, seed=seed)
    if tvd <= eq_tol and cmp_res.passed:
        return (True, f"high_shot_ideal_{eq_shots}")
    return (False, f"high_shot_non_equivalent (TVD={tvd:.4f})")


def summarize_evaluations(
    circuit_name: str,
    evaluations: Sequence[MutantEvaluation],
) -> MutationSummary:
    """Compute overall mutation counts, mutation score, and per-operator breakdown."""
    total = len(evaluations)
    invalid = sum(1 for e in evaluations if e.classification == "INVALID")
    killed = sum(1 for e in evaluations if e.classification == "KILLED")
    survived = sum(1 for e in evaluations if e.classification == "SURVIVED")
    equivalent = sum(1 for e in evaluations if e.classification == "EQUIVALENT")
    valid = total - invalid
    score = compute_mutation_score(killed, valid, equivalent)

    by_op: dict[str, list[MutantEvaluation]] = {}
    for ev in evaluations:
        by_op.setdefault(ev.operator, []).append(ev)

    operator_breakdown: dict[str, dict[str, Any]] = {}
    for op_name, items in sorted(by_op.items()):
        op_total = len(items)
        op_invalid = sum(1 for e in items if e.classification == "INVALID")
        op_killed = sum(1 for e in items if e.classification == "KILLED")
        op_survived = sum(1 for e in items if e.classification == "SURVIVED")
        op_equiv = sum(1 for e in items if e.classification == "EQUIVALENT")
        op_valid = op_total - op_invalid
        op_denom = op_valid - op_equiv
        op_score = compute_mutation_score(op_killed, op_valid, op_equiv) if op_denom > 0 else None
        operator_breakdown[op_name] = {
            "total": op_total,
            "valid": op_valid,
            "killed": op_killed,
            "survived": op_survived,
            "invalid": op_invalid,
            "equivalent": op_equiv,
            "eligible_killable": max(0, op_denom),
            "mutation_score": op_score,
            "mutation_score_display": f"{op_score:.2f}%" if op_score is not None else "N/A",
        }

    return MutationSummary(
        circuit_name=circuit_name,
        total_mutants=total,
        valid_mutants=valid,
        killed_mutants=killed,
        survived_mutants=survived,
        invalid_mutants=invalid,
        equivalent_mutants=equivalent,
        mutation_score=score,
        operator_breakdown=operator_breakdown,
    )


def analyze_mutants(
    original_circuit: QuantumCircuit,
    mutants: Sequence[Mutant],
    shots: int = 1000,
    noise_model: str = "ideal",
    noise_probability: float = 0.0,
    alpha: float | None = None,
    seed: int = 42,
    check_equivalence: bool = True,
    expected_distribution: dict[str, float] | None = None,
    correction_method: str = "none",
) -> tuple[list[MutantEvaluation], MutationSummary]:
    """Execute original and mutated circuits under identical settings and classify mutants."""
    circuit_name = original_circuit.name or "unnamed"
    if not mutants:
        return [], summarize_evaluations(circuit_name, [])

    oracle = QuantumTestOracle(alpha=alpha, seed=seed)
    orig_sim: SimulationResult = run_simulation(
        original_circuit,
        shots=shots,
        noise_model=noise_model,
        noise_probability=noise_probability,
        seed=seed,
    )

    evaluations: list[MutantEvaluation] = []
    for idx, mutant in enumerate(mutants):
        if not mutant.record.is_valid:
            evaluations.append(
                MutantEvaluation(
                    mutant_id=mutant.mutant_id,
                    circuit_name=circuit_name,
                    operator=mutant.record.operator,
                    original_gate=mutant.record.original_gate,
                    mutated_gate=mutant.record.mutated_gate,
                    qubit_indices=mutant.record.qubit_indices,
                    classification="INVALID",
                    shots=shots,
                    noise_model=noise_model,
                    noise_probability=float(noise_probability),
                    tvd=0.0,
                    p_value=1.0,
                    test_name="structural_validation",
                    execution_time_s=0.0,
                    equivalence_method="not_applicable",
                    explanation=f"INVALID: {mutant.record.error_message}",
                    original_probabilities=orig_sim.probabilities,
                    mutant_probabilities={},
                    oracle_result=None,
                )
            )
            continue

        try:
            mut_seed = seed + idx + 1
            mut_sim = run_simulation(
                mutant.circuit,
                shots=shots,
                noise_model=noise_model,
                noise_probability=noise_probability,
                seed=mut_seed,
            )
        except Exception as exc:
            evaluations.append(
                MutantEvaluation(
                    mutant_id=mutant.mutant_id,
                    circuit_name=circuit_name,
                    operator=mutant.record.operator,
                    original_gate=mutant.record.original_gate,
                    mutated_gate=mutant.record.mutated_gate,
                    qubit_indices=mutant.record.qubit_indices,
                    classification="INVALID",
                    shots=shots,
                    noise_model=noise_model,
                    noise_probability=float(noise_probability),
                    tvd=0.0,
                    p_value=1.0,
                    test_name="simulation_error",
                    execution_time_s=0.0,
                    equivalence_method="not_applicable",
                    explanation=f"INVALID: Simulation failed ({exc}).",
                    original_probabilities=orig_sim.probabilities,
                    mutant_probabilities={},
                    oracle_result=None,
                )
            )
            continue

        # Under ideal simulation with an exact theoretical expected distribution,
        # compare mutant counts against expected_distribution directly if provided;
        # under noisy or general conditions, compare original vs mutant two-sample executions.
        if expected_distribution is not None and (
            noise_model.strip().lower() == "ideal" or float(noise_probability) == 0.0
        ):
            oracle_res = oracle.evaluate_against_expected(
                observed_counts=mut_sim.counts,
                expected_distribution=expected_distribution,
                seed=mut_seed,
            )
        else:
            oracle_res = oracle.compare_executions(
                reference_counts=orig_sim.counts,
                candidate_counts=mut_sim.counts,
                seed=mut_seed,
            )

        # Collect valid oracle executions first so multiple-testing correction can be applied across batch
        evaluations.append(
            MutantEvaluation(
                mutant_id=mutant.mutant_id,
                circuit_name=circuit_name,
                operator=mutant.record.operator,
                original_gate=mutant.record.original_gate,
                mutated_gate=mutant.record.mutated_gate,
                qubit_indices=mutant.record.qubit_indices,
                classification="PENDING",
                shots=shots,
                noise_model=noise_model,
                noise_probability=float(noise_probability),
                tvd=oracle_res.tvd,
                p_value=oracle_res.p_value,
                test_name=oracle_res.test_name,
                execution_time_s=mut_sim.execution_time_s,
                equivalence_method="not_checked",
                explanation=oracle_res.explanation,
                original_probabilities=orig_sim.probabilities,
                mutant_probabilities=normalize_counts(
                    mut_sim.counts, num_bits=original_circuit.num_clbits
                ),
                raw_p_value=oracle_res.raw_p_value,
                adjusted_p_value=oracle_res.adjusted_p_value,
                correction_method=oracle_res.correction_method,
                oracle_result=oracle_res,
            )
        )

    # Apply multiple-testing correction across all valid oracle evaluations if requested
    valid_eval_indices = [
        i for i, ev in enumerate(evaluations) if ev.classification == "PENDING" and ev.oracle_result is not None
    ]
    if valid_eval_indices:
        raw_results = [evaluations[i].oracle_result for i in valid_eval_indices if evaluations[i].oracle_result is not None]
        if correction_method and correction_method.strip().lower() != "none":
            corrected_results = oracle.apply_batch_correction(
                raw_results, method=correction_method, alpha=oracle.alpha
            )
        else:
            corrected_results = raw_results

        mutant_by_id = {m.mutant_id: m for m in mutants}
        for eval_idx, corr_res in zip(valid_eval_indices, corrected_results):
            ev = evaluations[eval_idx]
            ev.oracle_result = corr_res
            ev.p_value = corr_res.p_value
            ev.raw_p_value = corr_res.raw_p_value
            ev.adjusted_p_value = corr_res.adjusted_p_value
            ev.correction_method = corr_res.correction_method
            ev.explanation = corr_res.explanation
            if not corr_res.passed:
                ev.classification = "KILLED"
                ev.equivalence_method = "not_checked"
            else:
                ev.classification = "SURVIVED"
                if check_equivalence:
                    mut_obj = mutant_by_id[ev.mutant_id]
                    is_equiv, eq_method = verify_behavioral_equivalence(
                        original_circuit, mut_obj.circuit, seed=seed + eval_idx + 1
                    )
                    ev.equivalence_method = eq_method
                    if is_equiv:
                        ev.classification = "EQUIVALENT"

    summary = summarize_evaluations(circuit_name, evaluations)
    return evaluations, summary
