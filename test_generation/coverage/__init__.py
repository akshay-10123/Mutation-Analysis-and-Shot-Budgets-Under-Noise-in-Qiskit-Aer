"""Quito-style Input, Output, and Input-Output Coverage testing package."""

from test_generation.coverage.coverage_analyzer import (
    QUITO_COMPATIBILITY_LIMITATIONS,
    CoverageEvaluationResult,
    compare_coverage_vs_baseline,
    evaluate_suite_on_program,
)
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

__all__ = [
    "CoverageEvaluationResult",
    "QUITO_COMPATIBILITY_LIMITATIONS",
    "compare_coverage_vs_baseline",
    "compute_input_coverage",
    "compute_input_output_coverage",
    "compute_output_coverage",
    "evaluate_suite_on_program",
    "extract_valid_io_pairs",
    "extract_valid_output_domain",
    "generate_input_coverage_suite",
    "generate_ioc_suite",
    "generate_output_coverage_suite",
]
