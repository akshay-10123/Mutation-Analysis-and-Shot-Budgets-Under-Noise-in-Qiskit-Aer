"""Shot budget analysis, accuracy diagnostics, and shot optimization."""

from shot_analysis.accuracy_analyzer import (
    analyze_diminishing_returns,
    analyze_operator_reliability_by_shots,
)
from shot_analysis.shot_experiment import ShotBudgetResult, run_shot_budget_experiment
from shot_analysis.shot_optimizer import ShotOptimizationResult, optimize_shot_budget

__all__ = [
    "ShotBudgetResult",
    "ShotOptimizationResult",
    "analyze_diminishing_returns",
    "analyze_operator_reliability_by_shots",
    "optimize_shot_budget",
    "run_shot_budget_experiment",
]
