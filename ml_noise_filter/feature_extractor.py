"""Feature extraction from quantum measurement distributions and circuit structure."""

from __future__ import annotations

import math
from typing import Mapping

import numpy as np
from qiskit import QuantumCircuit

from test_generation.expected_results import align_counts, normalize_counts
from test_generation.test_oracle import QuantumTestOracle, compute_total_variation_distance

FEATURE_COLUMNS = [
    "tvd",
    "l2_distance",
    "js_divergence",
    "cosine_similarity",
    "max_prob_diff",
    "cand_entropy",
    "ref_entropy",
    "entropy_diff",
    "cand_support_frac",
    "ref_support_frac",
    "unexpected_mass",
    "log10_shots",
    "stat_p_value",
    "neg_log10_p",
    "num_qubits",
    "gate_count_diff",
    "depth_diff",
    "two_qubit_gate_ratio",
]


def _shannon_entropy(probs: np.ndarray) -> float:
    p = probs[probs > 1e-12]
    if p.size == 0:
        return 0.0
    return float(-np.sum(p * np.log2(p)))


def _jensen_shannon_divergence(p: np.ndarray, q: np.ndarray) -> float:
    m = 0.5 * (p + q)
    def _kl(a: np.ndarray, b: np.ndarray) -> float:
        mask = (a > 1e-12) & (b > 1e-12)
        if not np.any(mask):
            return 0.0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))
    return max(0.0, 0.5 * _kl(p, m) + 0.5 * _kl(q, m))


def _count_non_measurement_gates(circuit: QuantumCircuit) -> tuple[int, int]:
    total = 0
    two_q = 0
    for inst in circuit.data:
        if inst.operation.name in {"measure", "barrier", "reset", "delay"}:
            continue
        total += 1
        if len(inst.qubits) >= 2:
            two_q += 1
    return total, two_q


def extract_features(
    reference_counts: Mapping[str, int],
    candidate_counts: Mapping[str, int],
    reference_circuit: QuantumCircuit,
    candidate_circuit: QuantumCircuit,
    oracle: QuantumTestOracle | None = None,
    seed: int = 42,
) -> dict[str, float]:
    """Extract leakage-free observable distribution and structural circuit features."""
    num_bits = reference_circuit.num_clbits
    ref_aligned = align_counts(reference_counts, num_bits=num_bits)
    cand_aligned = align_counts(candidate_counts, num_bits=num_bits)
    ref_probs_dict = normalize_counts(ref_aligned, num_bits=num_bits)
    cand_probs_dict = normalize_counts(cand_aligned, num_bits=num_bits)

    keys = sorted(ref_probs_dict.keys())
    p_ref = np.array([ref_probs_dict[k] for k in keys], dtype=np.float64)
    p_cand = np.array([cand_probs_dict[k] for k in keys], dtype=np.float64)

    tvd = compute_total_variation_distance(cand_probs_dict, ref_probs_dict)
    l2 = float(np.linalg.norm(p_cand - p_ref))
    jsd = _jensen_shannon_divergence(p_cand, p_ref)

    denom = float(np.linalg.norm(p_cand) * np.linalg.norm(p_ref))
    cos_sim = float(np.dot(p_cand, p_ref) / denom) if denom > 1e-12 else 0.0
    max_diff = float(np.max(np.abs(p_cand - p_ref)))

    cand_ent = _shannon_entropy(p_cand)
    ref_ent = _shannon_entropy(p_ref)
    domain_size = float(max(1, len(keys)))
    cand_sup = float(np.sum(p_cand > 1e-12) / domain_size)
    ref_sup = float(np.sum(p_ref > 1e-12) / domain_size)
    unexpected_mass = float(np.sum(p_cand[p_ref <= 1e-12]))

    total_shots = max(1, sum(cand_aligned.values()))
    eff_oracle = oracle or QuantumTestOracle(seed=seed)
    oracle_res = eff_oracle.compare_executions(ref_aligned, cand_aligned, seed=seed)
    p_val = float(oracle_res.raw_p_value if oracle_res.raw_p_value is not None else oracle_res.p_value)

    ref_gates, _ = _count_non_measurement_gates(reference_circuit)
    cand_gates, cand_2q = _count_non_measurement_gates(candidate_circuit)

    return {
        "tvd": float(tvd),
        "l2_distance": l2,
        "js_divergence": jsd,
        "cosine_similarity": cos_sim,
        "max_prob_diff": max_diff,
        "cand_entropy": cand_ent,
        "ref_entropy": ref_ent,
        "entropy_diff": float(cand_ent - ref_ent),
        "cand_support_frac": cand_sup,
        "ref_support_frac": ref_sup,
        "unexpected_mass": unexpected_mass,
        "log10_shots": float(math.log10(total_shots)),
        "stat_p_value": p_val,
        "neg_log10_p": float(-math.log10(max(p_val, 1e-12))),
        "num_qubits": float(candidate_circuit.num_qubits),
        "gate_count_diff": float(cand_gates - ref_gates),
        "depth_diff": float(candidate_circuit.depth() - reference_circuit.depth()),
        "two_qubit_gate_ratio": float(cand_2q / max(1, cand_gates)),
    }
