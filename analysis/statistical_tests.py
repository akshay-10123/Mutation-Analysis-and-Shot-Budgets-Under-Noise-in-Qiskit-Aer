"""Statistical hypothesis tests, assumption checks, and multiple-testing correction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np
from scipy import stats

SUPPORTED_CORRECTION_METHODS = ("none", "bonferroni", "holm", "benjamini-hochberg")


@dataclass
class HypothesisTestSummary:
    """Result of a formal statistical distribution test."""

    test_name: str
    hypothesis_type: str
    statistic: float
    p_value: float
    alpha: float
    reject_null: bool
    cochran_satisfied: bool
    assumptions_note: str


@dataclass
class MultipleTestingResult:
    """Result of applying a multiple-hypothesis testing correction."""

    method: str
    alpha: float
    raw_p_values: list[float]
    adjusted_p_values: list[float]
    rejected: list[bool]


STATISTICAL_ASSUMPTIONS = {
    "chi_square_gof": (
        "Goodness-of-fit test assuming independent multinomial shots, all active "
        "expected counts >= 1, and >= 80% of active bins with expected count >= 5 (Cochran's rule)."
    ),
    "monte_carlo_multinomial": (
        "Exact finite-sample multinomial TVD simulation under H0; valid for sparse expected "
        "counts and small shot budgets where asymptotic chi-square fails."
    ),
    "two_sample_chi_square": (
        "Two-sample independence test assuming two independent shot samples and pooled "
        "expected contingency cell counts satisfying Cochran's rule."
    ),
    "two_sample_mc_permutation": (
        "Nonparametric finite-sample two-sample Monte Carlo test conditioned on pooled "
        "empirical probabilities; valid for sparse contingency tables."
    ),
}


def validate_test_assumptions(
    expected_counts: np.ndarray,
    min_expected_chi2: float = 5.0,
) -> dict[str, object]:
    """Evaluate Cochran's rule and sparsity diagnostics for chi-square validity."""
    flat = np.asarray(expected_counts, dtype=np.float64).ravel()
    if flat.size == 0:
        return {
            "cochran_satisfied": False,
            "min_expected": 0.0,
            "pct_above_threshold": 0.0,
            "is_sparse": True,
            "recommended_test": "monte_carlo_fallback",
        }
    min_exp = float(np.min(flat))
    pct_above = float(np.mean(flat >= min_expected_chi2))
    cochran_ok = bool(min_exp >= 1.0 and pct_above >= 0.8)
    return {
        "cochran_satisfied": cochran_ok,
        "min_expected": min_exp,
        "pct_above_threshold": pct_above,
        "is_sparse": not cochran_ok,
        "recommended_test": "chi_square" if cochran_ok else "monte_carlo_fallback",
    }


def apply_multiple_testing_correction(
    p_values: Sequence[float],
    method: str = "holm",
    alpha: float = 0.05,
) -> MultipleTestingResult:
    """Adjust p-values for multiple comparisons (Bonferroni, Holm-Bonferroni, Benjamini-Hochberg)."""
    norm_method = method.strip().lower()
    alias_map = {
        "none": "none",
        "bonferroni": "bonferroni",
        "holm": "holm",
        "holm-bonferroni": "holm",
        "bh": "benjamini-hochberg",
        "fdr_bh": "benjamini-hochberg",
        "benjamini-hochberg": "benjamini-hochberg",
    }
    if norm_method not in alias_map:
        raise ValueError(
            f"Unsupported correction method '{method}'. Choose from {SUPPORTED_CORRECTION_METHODS}."
        )
    canon = alias_map[norm_method]
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must lie in (0, 1), got {alpha}.")

    raw = [min(1.0, max(0.0, float(p))) for p in p_values]
    m = len(raw)
    if m == 0:
        return MultipleTestingResult(
            method=canon, alpha=alpha, raw_p_values=[], adjusted_p_values=[], rejected=[]
        )

    if canon == "none":
        adj = list(raw)
    elif canon == "bonferroni":
        adj = [min(1.0, p * m) for p in raw]
    elif canon == "holm":
        order = np.argsort(raw)
        adj_sorted = np.empty(m, dtype=np.float64)
        running_max = 0.0
        for rank, idx in enumerate(order):
            candidate = (m - rank) * raw[int(idx)]
            running_max = max(running_max, candidate)
            adj_sorted[rank] = min(1.0, running_max)
        adj = [0.0] * m
        for rank, idx in enumerate(order):
            adj[int(idx)] = float(adj_sorted[rank])
    else:  # benjamini-hochberg step-up FDR control
        order = np.argsort(raw)
        adj_sorted = np.empty(m, dtype=np.float64)
        running_min = 1.0
        for rank in range(m - 1, -1, -1):
            idx = int(order[rank])
            candidate = (m / float(rank + 1)) * raw[idx]
            running_min = min(running_min, candidate)
            adj_sorted[rank] = min(1.0, running_min)
        adj = [0.0] * m
        for rank, idx in enumerate(order):
            adj[int(idx)] = float(adj_sorted[rank])

    rejected = [bool(p_adj < alpha) for p_adj in adj]
    return MultipleTestingResult(
        method=canon,
        alpha=float(alpha),
        raw_p_values=raw,
        adjusted_p_values=adj,
        rejected=rejected,
    )


def compare_counts_statistically(
    counts_a: Mapping[str, int],
    counts_b: Mapping[str, int],
    alpha: float = 0.05,
    min_expected_chi2: float = 5.0,
    monte_carlo_samples: int = 2000,
    seed: int = 42,
) -> HypothesisTestSummary:
    """Run a two-sample chi-square or Monte Carlo test between two count dictionaries."""
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must lie in (0, 1), got {alpha}.")

    sample_key = next(iter(counts_a.keys()), None) or next(iter(counts_b.keys()), None)
    if sample_key is None:
        raise ValueError("Cannot compare two empty count dictionaries.")
    num_bits = len(sample_key.replace(" ", ""))

    from test_generation.expected_results import align_counts

    aligned_a = align_counts(counts_a, num_bits=num_bits)
    aligned_b = align_counts(counts_b, num_bits=num_bits)
    n_a = sum(aligned_a.values())
    n_b = sum(aligned_b.values())
    if n_a <= 0 or n_b <= 0:
        raise ValueError("Both count dictionaries must have positive total shots.")

    keys = sorted(aligned_a.keys())
    vec_a = np.array([aligned_a[k] for k in keys], dtype=np.int64)
    vec_b = np.array([aligned_b[k] for k in keys], dtype=np.int64)
    active = (vec_a + vec_b) > 0
    vec_a_act = vec_a[active]
    vec_b_act = vec_b[active]

    if len(vec_a_act) <= 1:
        return HypothesisTestSummary(
            test_name="identical_single_bin",
            hypothesis_type="two_sample",
            statistic=0.0,
            p_value=1.0,
            alpha=alpha,
            reject_null=False,
            cochran_satisfied=True,
            assumptions_note="All shots fall in a single identical bitstring.",
        )

    table = np.vstack([vec_a_act, vec_b_act])
    row_sums = table.sum(axis=1, keepdims=True)
    col_sums = table.sum(axis=0, keepdims=True)
    total = float(table.sum())
    expected = (row_sums @ col_sums) / total
    assump = validate_test_assumptions(expected, min_expected_chi2=min_expected_chi2)
    cochran_ok = bool(assump["cochran_satisfied"])

    if cochran_ok:
        stat_val, p_val, _, _ = stats.chi2_contingency(table)
        test_name = "two_sample_chi_square"
        stat_float = float(stat_val)
        p_float = float(p_val)
    else:
        rng = np.random.default_rng(seed)
        pooled_probs = col_sums.ravel() / total
        sim_a = rng.multinomial(n_a, pooled_probs, size=monte_carlo_samples) / float(n_a)
        sim_b = rng.multinomial(n_b, pooled_probs, size=monte_carlo_samples) / float(n_b)
        obs_tvd = 0.5 * np.abs((vec_a_act / float(n_a)) - (vec_b_act / float(n_b))).sum()
        sim_tvds = 0.5 * np.abs(sim_a - sim_b).sum(axis=1)
        exceed = int(np.sum(sim_tvds >= obs_tvd - 1e-12))
        p_float = float((exceed + 1) / (monte_carlo_samples + 1))
        stat_float = float(obs_tvd)
        test_name = "two_sample_mc_permutation"

    return HypothesisTestSummary(
        test_name=test_name,
        hypothesis_type="two_sample",
        statistic=stat_float,
        p_value=p_float,
        alpha=alpha,
        reject_null=bool(p_float < alpha),
        cochran_satisfied=cochran_ok,
        assumptions_note=STATISTICAL_ASSUMPTIONS[test_name],
    )
