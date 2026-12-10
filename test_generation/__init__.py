"""Test case generation, expected distributions, and statistical test oracle."""

from test_generation.expected_results import (
    align_counts,
    all_bitstrings,
    get_expected_distribution,
    normalize_counts,
)
from test_generation.test_generator import QuantumTestCase, generate_test_configurations
from test_generation.test_oracle import (
    OracleResult,
    QuantumTestOracle,
    compute_total_variation_distance,
)

__all__ = [
    "OracleResult",
    "QuantumTestCase",
    "QuantumTestOracle",
    "align_counts",
    "all_bitstrings",
    "compute_total_variation_distance",
    "generate_test_configurations",
    "get_expected_distribution",
    "normalize_counts",
]
