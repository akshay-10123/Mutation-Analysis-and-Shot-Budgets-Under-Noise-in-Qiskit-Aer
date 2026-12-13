"""Quito-style Input Coverage (IC) computation and test suite generation."""

from __future__ import annotations

from typing import Sequence

import numpy as np


def compute_input_coverage(
    selected_inputs: Sequence[str],
    valid_inputs: Sequence[str],
) -> float:
    """Compute Input Coverage: |covered_valid_inputs| / |all_valid_inputs|."""
    if not valid_inputs:
        return 1.0
    valid_set = set(valid_inputs)
    covered = set(selected_inputs) & valid_set
    return float(len(covered) / float(len(valid_set)))


def generate_input_coverage_suite(
    valid_inputs: Sequence[str],
    budget: int | None = None,
    seed: int = 42,
) -> list[str]:
    """Generate a test suite prioritizing maximal Input Coverage within budget."""
    inputs = list(dict.fromkeys(valid_inputs))
    if not inputs:
        return []
    rng = np.random.default_rng(int(seed))
    shuffled = list(inputs)
    rng.shuffle(shuffled)
    if budget is None or budget >= len(shuffled):
        return shuffled
    return shuffled[: max(1, int(budget))]
