"""Statistical hypothesis tests and assumptions documentation for distribution comparison."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
from scipy import stats

from test_generation.expected_results import align_counts


@dataclass
class HypothesisTestSummary:
    """Result of a formal statistical distribution test."""

    test_name: str
    statistic: float
    p_value: float
    alpha: float
    reject_null: bool
    cochran_satisfied: bool
    assumptions_note: str


STATISTICAL_ASSUMPTIONS = {
    "chi_square_gof": (
        "Assumes independent multinomial shots, all active expected counts >= 1, "
        "and at least 80% of active bins have expected count >= 5 (Cochran's rule)."
    ),
    "monte_carlo_multinomial": (
        "Exact finite-sample simulation under H0; valid for sparse expected counts "
        "and small shot budgets where asymptotic chi-square fails."
    ),
    "two_sample_chi_square": (
        "Assumes two independent shot samples and pooled expected contingency cell "
        "counts satisfying Cochran's rule."
    ),
    "two_sample_mc_permutation": (
        "Nonparametric finite-sample Monte Carlo test conditioned on pooled empirical "
        "probabilities; valid for sparse counts."
    ),
}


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

    cochran_ok = bool(
        np.all(expected >= 1.0) and np.mean(expected >= min_expected_chi2) >= 0.8
    )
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
        statistic=stat_float,
        p_value=p_float,
        alpha=alpha,
        reject_null=bool(p_float < alpha),
        cochran_satisfied=cochran_ok,
        assumptions_note=STATISTICAL_ASSUMPTIONS[test_name],
    )
