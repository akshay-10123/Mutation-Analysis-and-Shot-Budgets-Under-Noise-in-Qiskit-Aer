"""Quito-style Output Coverage (OC) computation and coverage-guided generation."""

from __future__ import annotations

from typing import Mapping, Sequence


def extract_valid_output_domain(
    io_specification: Mapping[str, Mapping[str, float]],
    prob_tol: float = 1e-12,
) -> set[str]:
    """Return all output bitstrings with positive probability under at least one input."""
    valid_outputs: set[str] = set()
    for out_dist in io_specification.values():
        for out_str, prob in out_dist.items():
            if float(prob) > prob_tol:
                valid_outputs.add(str(out_str))
    return valid_outputs


def compute_output_coverage(
    observed_outputs: set[str] | Sequence[str],
    valid_output_domain: set[str],
) -> float:
    """Compute Output Coverage: |observed_valid_outputs| / |valid_output_domain|."""
    if not valid_output_domain:
        return 1.0
    covered = set(observed_outputs) & valid_output_domain
    return float(len(covered) / float(len(valid_output_domain)))


def generate_output_coverage_suite(
    io_specification: Mapping[str, Mapping[str, float]],
    budget: int | None = None,
    prob_tol: float = 1e-12,
) -> list[str]:
    """Greedily select inputs covering the maximum number of distinct expected outputs."""
    valid_outputs = extract_valid_output_domain(io_specification, prob_tol=prob_tol)
    uncovered = set(valid_outputs)
    selected: list[str] = []
    remaining = list(io_specification.keys())
    max_len = len(remaining) if budget is None else max(1, int(budget))

    while uncovered and remaining and len(selected) < max_len:
        best_inp = max(
            remaining,
            key=lambda x: sum(
                1 for out, p in io_specification[x].items() if float(p) > prob_tol and out in uncovered
            ),
        )
        gain = sum(
            1
            for out, p in io_specification[best_inp].items()
            if float(p) > prob_tol and out in uncovered
        )
        if gain == 0:
            break
        selected.append(best_inp)
        remaining.remove(best_inp)
        for out, p in io_specification[best_inp].items():
            if float(p) > prob_tol:
                uncovered.discard(out)

    return selected
