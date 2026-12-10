"""Shot budget optimizer identifying minimum reliable shot configurations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from config_loader import load_config


@dataclass
class ShotOptimizationResult:
    """Recommendation returned by the shot budget optimizer."""

    target_reliability: float
    require_ci_lower: bool
    target_met: bool
    optimal_shots: int | None
    achieved_accuracy: float
    accuracy_ci_low: float
    accuracy_ci_high: float
    mean_execution_time_s: float
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize optimization output to dictionary."""
        return asdict(self)


def optimize_shot_budget(
    summary_df: pd.DataFrame,
    target_reliability: float | None = None,
    require_ci_lower: bool = False,
) -> ShotOptimizationResult:
    """Identify the minimum tested shot budget meeting the target detection reliability."""
    cfg = load_config().get("shot_analysis", {})
    target = float(
        target_reliability
        if target_reliability is not None
        else cfg.get("reliability_target", 0.90)
    )
    if not (0.0 < target <= 1.0):
        raise ValueError(f"target_reliability must lie in (0, 1], got {target}.")

    if summary_df.empty:
        return ShotOptimizationResult(
            target_reliability=target,
            require_ci_lower=require_ci_lower,
            target_met=False,
            optimal_shots=None,
            achieved_accuracy=0.0,
            accuracy_ci_low=0.0,
            accuracy_ci_high=0.0,
            mean_execution_time_s=0.0,
            explanation="No shot experiment data available to optimize.",
        )

    ordered = summary_df.sort_values("shots").reset_index(drop=True)
    metric_col = "accuracy_ci_low" if require_ci_lower else "detection_accuracy"

    for _, row in ordered.iterrows():
        if float(row[metric_col]) >= target:
            opt_shots = int(row["shots"])
            acc = float(row["detection_accuracy"])
            ci_l = float(row.get("accuracy_ci_low", acc))
            ci_h = float(row.get("accuracy_ci_high", acc))
            t_s = float(row.get("mean_execution_time_s", 0.0))
            return ShotOptimizationResult(
                target_reliability=target,
                require_ci_lower=require_ci_lower,
                target_met=True,
                optimal_shots=opt_shots,
                achieved_accuracy=acc,
                accuracy_ci_low=ci_l,
                accuracy_ci_high=ci_h,
                mean_execution_time_s=t_s,
                explanation=(
                    f"Minimum tested shot budget meeting {target:.1%} reliability "
                    f"({'lower CI' if require_ci_lower else 'mean accuracy'}) is {opt_shots} shots "
                    f"(accuracy={acc:.4f}, 95% CI=[{ci_l:.4f}, {ci_h:.4f}], mean time={t_s:.4f}s)."
                ),
            )

    best_idx = int(ordered["detection_accuracy"].idxmax())
    best_row = ordered.loc[best_idx]
    return ShotOptimizationResult(
        target_reliability=target,
        require_ci_lower=require_ci_lower,
        target_met=False,
        optimal_shots=None,
        achieved_accuracy=float(best_row["detection_accuracy"]),
        accuracy_ci_low=float(best_row.get("accuracy_ci_low", 0.0)),
        accuracy_ci_high=float(best_row.get("accuracy_ci_high", 0.0)),
        mean_execution_time_s=float(best_row.get("mean_execution_time_s", 0.0)),
        explanation=(
            f"No tested shot budget reached target {target:.1%}. Best observed accuracy was "
            f"{best_row['detection_accuracy']:.4f} at {int(best_row['shots'])} shots."
        ),
    )
