"""Statistical metrics, hypothesis tests, result analyzers, and report generation."""

from analysis.metrics import (
    ClassificationMetrics,
    compute_classification_metrics,
    mean_confidence_interval,
    mutation_detection_rate,
    mutation_score,
    shot_efficiency,
    total_variation_distance,
    wilson_confidence_interval,
)
from analysis.report_generator import export_dataframe_csv, generate_markdown_report
from analysis.result_analyzer import (
    summarize_mutation_dataframe,
    summarize_noise_dataframe,
    summarize_shot_dataframe,
)
from analysis.statistical_tests import (
    STATISTICAL_ASSUMPTIONS,
    SUPPORTED_CORRECTION_METHODS,
    HypothesisTestSummary,
    MultipleTestingResult,
    apply_multiple_testing_correction,
    compare_counts_statistically,
    validate_test_assumptions,
)

__all__ = [
    "ClassificationMetrics",
    "HypothesisTestSummary",
    "MultipleTestingResult",
    "STATISTICAL_ASSUMPTIONS",
    "SUPPORTED_CORRECTION_METHODS",
    "apply_multiple_testing_correction",
    "compare_counts_statistically",
    "compute_classification_metrics",
    "export_dataframe_csv",
    "generate_markdown_report",
    "mean_confidence_interval",
    "mutation_detection_rate",
    "mutation_score",
    "shot_efficiency",
    "summarize_mutation_dataframe",
    "summarize_noise_dataframe",
    "summarize_shot_dataframe",
    "total_variation_distance",
    "validate_test_assumptions",
    "wilson_confidence_interval",
]
