"""Quito-style Input-Output Coverage (IOC) computation and suite selection."""

from __future__ import annotations

from typing import Iterable, Mapping


def extract_valid_io_pairs(
    io_specification: Mapping[str, Mapping[str, float]],
    prob_tol: float = 1e-12,
) -> set[tuple[str, str]]:
    """Return all valid (input, output) pairs with positive expected probability."""
    pairs: set[tuple[str, str]] = set()
    for inp, out_dist in io_specification.items():
        for out, prob in out_dist.items():
            if float(prob) > prob_tol:
                pairs.add((str(inp), str(out)))
    return pairs


def compute_input_output_coverage(
    observed_pairs: Iterable[tuple[str, str]],
    valid_io_pairs: set[tuple[str, str]],
) -> float:
    """Compute Input-Output Coverage: |observed_valid_pairs| / |all_valid_io_pairs|."""
    if not valid_io_pairs:
        return 1.0
    covered = set(observed_pairs) & valid_io_pairs
    return float(len(covered) / float(len(valid_io_pairs)))


def generate_ioc_suite(
    io_specification: Mapping[str, Mapping[str, float]],
    budget: int | None = None,
    prob_tol: float = 1e-12,
) -> list[str]:
    """Select inputs maximizing (input, output) pair coverage within budget."""
    # Covering distinct inputs ranked by number of valid output states maximizes IOC per step
    ranked = sorted(
        io_specification.keys(),
        key=lambda x: sum(1 for p in io_specification[x].values() if float(p) > prob_tol),
        reverse=True,
    )
    if budget is None or budget >= len(ranked):
        return ranked
    return ranked[: max(1, int(budget))]
