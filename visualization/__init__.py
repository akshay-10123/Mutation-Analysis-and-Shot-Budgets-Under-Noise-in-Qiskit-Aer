"""Visualization suite for mutation, shot budget, and noise analysis."""

from visualization.mutation_plots import (
    compute_operator_score_rows,
    plotly_killed_vs_survived,
    plotly_mutation_score_by_operator,
    plotly_original_vs_mutated,
    save_killed_vs_survived_plot,
    save_mutation_score_by_operator_plot,
    save_original_vs_mutated_plot,
)
from visualization.noise_plots import (
    plotly_accuracy_vs_shots_by_noise,
    plotly_ideal_vs_noisy_distribution,
    plotly_noise_model_comparison,
    plotly_noise_probability_vs_mutation_score,
    save_accuracy_vs_shots_by_noise_plot,
    save_ideal_vs_noisy_distribution_plot,
    save_noise_model_comparison_plot,
    save_noise_probability_vs_mutation_score_plot,
)
from visualization.shot_plots import (
    plotly_confusion_matrix,
    plotly_shots_vs_execution_time,
    plotly_shots_vs_reliability,
    save_confusion_matrix_plot,
    save_shots_vs_execution_time_plot,
    save_shots_vs_reliability_plot,
)

__all__ = [
    "compute_operator_score_rows",
    "plotly_accuracy_vs_shots_by_noise",
    "plotly_confusion_matrix",
    "plotly_ideal_vs_noisy_distribution",
    "plotly_killed_vs_survived",
    "plotly_mutation_score_by_operator",
    "plotly_noise_model_comparison",
    "plotly_noise_probability_vs_mutation_score",
    "plotly_original_vs_mutated",
    "plotly_shots_vs_execution_time",
    "plotly_shots_vs_reliability",
    "save_accuracy_vs_shots_by_noise_plot",
    "save_confusion_matrix_plot",
    "save_ideal_vs_noisy_distribution_plot",
    "save_killed_vs_survived_plot",
    "save_mutation_score_by_operator_plot",
    "save_noise_model_comparison_plot",
    "save_noise_probability_vs_mutation_score_plot",
    "save_original_vs_mutated_plot",
    "save_shots_vs_execution_time_plot",
    "save_shots_vs_reliability_plot",
]
