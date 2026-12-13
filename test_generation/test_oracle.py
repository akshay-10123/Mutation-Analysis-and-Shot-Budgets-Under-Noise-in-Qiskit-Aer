"""Statistical test oracle for evaluating quantum measurement distributions."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping, Sequence

import numpy as np
from scipy import stats

from analysis.statistical_tests import (
    apply_multiple_testing_correction,
    validate_test_assumptions,
)
from config_loader import load_config
from test_generation.expected_results import align_counts, normalize_counts


@dataclass
class OracleResult:
    """Structured evaluation outcome produced by the statistical test oracle."""

    status: str  # "PASS" or "FAIL"
    passed: bool
    observed_distribution: dict[str, float]
    expected_distribution: dict[str, float]
    tvd: float
    test_name: str
    statistic: float
    p_value: float
    alpha: float
    tvd_confidence_interval: tuple[float, float]
    total_shots: int
    explanation: str
    raw_p_value: float | None = None
    adjusted_p_value: float | None = None
    correction_method: str = "none"
    hypothesis_type: str = "goodness_of_fit"
    assumptions_valid: bool = True

    def __post_init__(self) -> None:
        if self.raw_p_value is None:
            self.raw_p_value = float(self.p_value)
        if self.adjusted_p_value is None:
            self.adjusted_p_value = float(self.p_value)

    def to_dict(self) -> dict[str, Any]:
        """Convert the oracle result into a JSON-serializable dictionary."""
        data = asdict(self)
        data["tvd_confidence_interval"] = list(self.tvd_confidence_interval)
        return data


def compute_total_variation_distance(
    p: Mapping[str, float],
    q: Mapping[str, float],
) -> float:
    """Compute Total Variation Distance: TV(P, Q) = 0.5 * sum_x |P(x) - Q(x)|."""
    keys = set(p.keys()) | set(q.keys())
    return float(0.5 * sum(abs(float(p.get(k, 0.0)) - float(q.get(k, 0.0))) for k in keys))


def _bootstrap_tvd_ci(
    obs_probs: np.ndarray,
    ref_probs: np.ndarray,
    n_obs: int,
    n_ref: int | None,
    rng: np.random.Generator,
    confidence_level: float = 0.95,
    n_boot: int = 400,
) -> tuple[float, float]:
    """Estimate a bootstrap confidence interval for Total Variation Distance."""
    if n_obs <= 0:
        return (0.0, 0.0)
    obs_p = obs_probs / obs_probs.sum() if obs_probs.sum() > 0 else obs_probs
    ref_p = ref_probs / ref_probs.sum() if ref_probs.sum() > 0 else ref_probs

    boot_obs = rng.multinomial(n_obs, obs_p, size=n_boot) / float(n_obs)
    if n_ref is not None and n_ref > 0:
        boot_ref = rng.multinomial(n_ref, ref_p, size=n_boot) / float(n_ref)
    else:
        boot_ref = np.broadcast_to(ref_p, boot_obs.shape)

    tvds = 0.5 * np.abs(boot_obs - boot_ref).sum(axis=1)
    alpha_ci = (1.0 - confidence_level) / 2.0
    low = float(np.quantile(tvds, alpha_ci))
    high = float(np.quantile(tvds, 1.0 - alpha_ci))
    return (max(0.0, low), min(1.0, high))


class QuantumTestOracle:
    """Evaluates whether observed quantum circuit counts agree with a reference."""

    def __init__(
        self,
        alpha: float | None = None,
        tvd_threshold: float | None = None,
        min_expected_count_chi2: float | None = None,
        monte_carlo_samples: int | None = None,
        confidence_level: float | None = None,
        seed: int | None = None,
    ) -> None:
        cfg = load_config().get("test_oracle", {})
        default_seed = load_config().get("project", {}).get("random_seed", 42)
        self.alpha = float(alpha if alpha is not None else cfg.get("significance_level", 0.05))
        self.tvd_threshold = float(
            tvd_threshold if tvd_threshold is not None else cfg.get("tvd_threshold", 0.08)
        )
        self.min_expected_count_chi2 = float(
            min_expected_count_chi2
            if min_expected_count_chi2 is not None
            else cfg.get("min_expected_count_chi2", 5.0)
        )
        self.monte_carlo_samples = int(
            monte_carlo_samples
            if monte_carlo_samples is not None
            else cfg.get("monte_carlo_samples", 2000)
        )
        self.confidence_level = float(
            confidence_level
            if confidence_level is not None
            else cfg.get("confidence_level", 0.95)
        )
        self.seed = int(seed if seed is not None else default_seed)

        if not (0.0 < self.alpha < 1.0):
            raise ValueError(f"Significance level alpha must be in (0, 1), got {self.alpha}.")

    def evaluate_against_expected(
        self,
        observed_counts: Mapping[str, int],
        expected_distribution: Mapping[str, float],
        seed: int | None = None,
        enforce_tvd_threshold: bool = False,
    ) -> OracleResult:
        """Compare observed measurement counts against a theoretical distribution.

        Uses Pearson chi-square goodness-of-fit when Cochran's rule holds
        (all expected counts >= 1 and >= 80% >= min_expected_count_chi2),
        and falls back to an exact Monte Carlo multinomial TVD test when sparse.
        Any count observed in a zero-probability bin triggers an immediate FAIL.
        """
        num_bits = len(next(iter(expected_distribution.keys())))
        aligned_obs = align_counts(observed_counts, num_bits=num_bits)
        obs_dist = normalize_counts(aligned_obs, num_bits=num_bits)
        exp_dist = {k: float(expected_distribution.get(k, 0.0)) for k in aligned_obs}

        total_shots = sum(aligned_obs.values())
        if total_shots <= 0:
            raise ValueError("Observed counts must sum to a positive number of shots.")

        tvd = compute_total_variation_distance(obs_dist, exp_dist)
        rng = np.random.default_rng(self.seed if seed is None else seed)

        keys = sorted(aligned_obs.keys())
        obs_vec = np.array([aligned_obs[k] for k in keys], dtype=np.int64)
        exp_probs = np.array([exp_dist[k] for k in keys], dtype=np.float64)
        exp_probs = exp_probs / exp_probs.sum()

        ci = _bootstrap_tvd_ci(
            obs_vec.astype(np.float64),
            exp_probs,
            total_shots,
            None,
            rng,
            self.confidence_level,
        )

        # Check forbidden bins (exact zero ideal probability)
        zero_mask = exp_probs <= 1e-12
        forbidden_hits = int(obs_vec[zero_mask].sum())
        if forbidden_hits > 0:
            return OracleResult(
                status="FAIL",
                passed=False,
                observed_distribution=obs_dist,
                expected_distribution=exp_dist,
                tvd=tvd,
                test_name="forbidden_outcome_check",
                statistic=float(forbidden_hits),
                p_value=0.0,
                alpha=self.alpha,
                tvd_confidence_interval=ci,
                total_shots=total_shots,
                explanation=(
                    f"FAIL: Observed {forbidden_hits} shots in zero-probability bitstrings "
                    f"(TVD={tvd:.4f}, p=0.0 < alpha={self.alpha})."
                ),
            )

        active_mask = ~zero_mask
        obs_active = obs_vec[active_mask]
        probs_active = exp_probs[active_mask]
        probs_active = probs_active / probs_active.sum()
        expected_counts = probs_active * total_shots

        if len(obs_active) == 1:
            # Degenerate single-outcome ideal distribution with zero forbidden hits
            return OracleResult(
                status="PASS",
                passed=True,
                observed_distribution=obs_dist,
                expected_distribution=exp_dist,
                tvd=tvd,
                test_name="deterministic_support_check",
                statistic=0.0,
                p_value=1.0,
                alpha=self.alpha,
                tvd_confidence_interval=ci,
                total_shots=total_shots,
                explanation=(
                    f"PASS: All {total_shots} shots landed in the sole expected outcome "
                    f"(TVD={tvd:.4f})."
                ),
            )

        assump = validate_test_assumptions(
            expected_counts, min_expected_chi2=self.min_expected_count_chi2
        )
        cochran_ok = bool(assump["cochran_satisfied"])

        if cochran_ok:
            stat_val, p_val = stats.chisquare(f_obs=obs_active, f_exp=expected_counts)
            test_name = "chi_square_gof"
            stat_float = float(stat_val)
            p_float = float(p_val)
        else:
            # Monte Carlo multinomial goodness-of-fit using TVD as test statistic
            mc_draws = rng.multinomial(total_shots, probs_active, size=self.monte_carlo_samples)
            mc_probs = mc_draws / float(total_shots)
            mc_tvds = 0.5 * np.abs(mc_probs - probs_active).sum(axis=1)
            obs_tvd_active = 0.5 * np.abs((obs_active / float(total_shots)) - probs_active).sum()
            exceed = int(np.sum(mc_tvds >= obs_tvd_active - 1e-12))
            p_float = float((exceed + 1) / (self.monte_carlo_samples + 1))
            stat_float = float(obs_tvd_active)
            test_name = "monte_carlo_multinomial"

        passed = p_float >= self.alpha
        if enforce_tvd_threshold and tvd > self.tvd_threshold:
            passed = False

        status = "PASS" if passed else "FAIL"
        explanation = (
            f"{status}: {test_name} yielded statistic={stat_float:.4f}, "
            f"p={p_float:.4f} (alpha={self.alpha}), TVD={tvd:.4f}."
        )
        return OracleResult(
            status=status,
            passed=passed,
            observed_distribution=obs_dist,
            expected_distribution=exp_dist,
            tvd=tvd,
            test_name=test_name,
            statistic=stat_float,
            p_value=p_float,
            alpha=self.alpha,
            tvd_confidence_interval=ci,
            total_shots=total_shots,
            explanation=explanation,
            raw_p_value=p_float,
            adjusted_p_value=p_float,
            correction_method="none",
            hypothesis_type="goodness_of_fit",
            assumptions_valid=True,
        )

    def compare_executions(
        self,
        reference_counts: Mapping[str, int],
        candidate_counts: Mapping[str, int],
        seed: int | None = None,
        enforce_tvd_threshold: bool = False,
    ) -> OracleResult:
        """Two-sample statistical test comparing original vs. mutant measurement counts.

        Appropriate for both ideal and noisy executions where both distributions are
        subject to finite-shot sampling variance.
        """
        sample_key = next(iter(reference_counts.keys()), None) or next(
            iter(candidate_counts.keys()), None
        )
        if sample_key is None:
            raise ValueError("Both reference_counts and candidate_counts are empty.")
        num_bits = len(sample_key.replace(" ", ""))

        ref_aligned = align_counts(reference_counts, num_bits=num_bits)
        cand_aligned = align_counts(candidate_counts, num_bits=num_bits)

        n_ref = sum(ref_aligned.values())
        n_cand = sum(cand_aligned.values())
        if n_ref <= 0 or n_cand <= 0:
            raise ValueError("Reference and candidate counts must both have positive shots.")

        ref_dist = normalize_counts(ref_aligned, num_bits=num_bits)
        cand_dist = normalize_counts(cand_aligned, num_bits=num_bits)
        tvd = compute_total_variation_distance(cand_dist, ref_dist)

        keys = sorted(ref_aligned.keys())
        ref_vec = np.array([ref_aligned[k] for k in keys], dtype=np.int64)
        cand_vec = np.array([cand_aligned[k] for k in keys], dtype=np.int64)

        rng = np.random.default_rng(self.seed if seed is None else seed)
        ci = _bootstrap_tvd_ci(
            cand_vec.astype(np.float64),
            ref_vec.astype(np.float64),
            n_cand,
            n_ref,
            rng,
            self.confidence_level,
        )

        # Restrict contingency table to bitstrings observed in at least one execution
        active_mask = (ref_vec + cand_vec) > 0
        ref_active = ref_vec[active_mask]
        cand_active = cand_vec[active_mask]

        if len(ref_active) <= 1:
            return OracleResult(
                status="PASS",
                passed=True,
                observed_distribution=cand_dist,
                expected_distribution=ref_dist,
                tvd=tvd,
                test_name="two_sample_identical_support",
                statistic=0.0,
                p_value=1.0,
                alpha=self.alpha,
                tvd_confidence_interval=ci,
                total_shots=n_cand,
                explanation="PASS: Both circuits produced the same single outcome.",
            )

        contingency = np.vstack([ref_active, cand_active])
        # Compute expected counts under H0: identical distributions
        row_sums = contingency.sum(axis=1, keepdims=True)
        col_sums = contingency.sum(axis=0, keepdims=True)
        total_both = float(contingency.sum())
        expected_table = (row_sums @ col_sums) / total_both

        assump = validate_test_assumptions(
            expected_table, min_expected_chi2=self.min_expected_count_chi2
        )
        cochran_ok = bool(assump["cochran_satisfied"])

        if cochran_ok:
            stat_val, p_val, _, _ = stats.chi2_contingency(contingency)
            test_name = "two_sample_chi_square"
            stat_float = float(stat_val)
            p_float = float(p_val)
        else:
            # Monte Carlo two-sample test conditional on pooled empirical distribution
            pooled_probs = col_sums.ravel() / total_both
            sim_ref = rng.multinomial(n_ref, pooled_probs, size=self.monte_carlo_samples) / float(
                n_ref
            )
            sim_cand = rng.multinomial(
                n_cand, pooled_probs, size=self.monte_carlo_samples
            ) / float(n_cand)
            sim_tvds = 0.5 * np.abs(sim_cand - sim_ref).sum(axis=1)
            exceed = int(np.sum(sim_tvds >= tvd - 1e-12))
            p_float = float((exceed + 1) / (self.monte_carlo_samples + 1))
            stat_float = float(tvd)
            test_name = "two_sample_mc_permutation"

        passed = p_float >= self.alpha
        if enforce_tvd_threshold and tvd > self.tvd_threshold:
            passed = False

        status = "PASS" if passed else "FAIL"
        explanation = (
            f"{status}: {test_name} comparing candidate vs reference yielded "
            f"statistic={stat_float:.4f}, p={p_float:.4f} (alpha={self.alpha}), TVD={tvd:.4f}."
        )
        return OracleResult(
            status=status,
            passed=passed,
            observed_distribution=cand_dist,
            expected_distribution=ref_dist,
            tvd=tvd,
            test_name=test_name,
            statistic=stat_float,
            p_value=p_float,
            alpha=self.alpha,
            tvd_confidence_interval=ci,
            total_shots=n_cand,
            explanation=explanation,
            raw_p_value=p_float,
            adjusted_p_value=p_float,
            correction_method="none",
            hypothesis_type="two_sample",
            assumptions_valid=True,
        )

    def apply_batch_correction(
        self,
        results: Sequence[OracleResult],
        method: str = "holm",
        alpha: float | None = None,
        enforce_tvd_threshold: bool = False,
    ) -> list[OracleResult]:
        """Apply multiple-testing p-value correction across a batch of OracleResults."""
        if not results:
            return []
        eff_alpha = float(self.alpha if alpha is None else alpha)
        raw_ps = [float(r.raw_p_value if r.raw_p_value is not None else r.p_value) for r in results]
        mt = apply_multiple_testing_correction(raw_ps, method=method, alpha=eff_alpha)

        updated: list[OracleResult] = []
        for res, raw_p, adj_p, rejected in zip(
            results, mt.raw_p_values, mt.adjusted_p_values, mt.rejected
        ):
            passed = not rejected
            if enforce_tvd_threshold and res.tvd > self.tvd_threshold:
                passed = False
            status = "PASS" if passed else "FAIL"
            updated.append(
                OracleResult(
                    status=status,
                    passed=passed,
                    observed_distribution=res.observed_distribution,
                    expected_distribution=res.expected_distribution,
                    tvd=res.tvd,
                    test_name=res.test_name,
                    statistic=res.statistic,
                    p_value=adj_p,
                    alpha=eff_alpha,
                    tvd_confidence_interval=res.tvd_confidence_interval,
                    total_shots=res.total_shots,
                    explanation=(
                        f"{status}: {res.test_name} ({res.hypothesis_type}) "
                        f"raw_p={raw_p:.4g}, adj_p={adj_p:.4g} [{mt.method}, alpha={eff_alpha}], "
                        f"TVD={res.tvd:.4f}."
                    ),
                    raw_p_value=raw_p,
                    adjusted_p_value=adj_p,
                    correction_method=mt.method,
                    hypothesis_type=res.hypothesis_type,
                    assumptions_valid=res.assumptions_valid,
                )
            )
        return updated
