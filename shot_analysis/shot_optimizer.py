"""Shot budget optimizer enforcing dual detection-rate and false-alarm-rate constraints."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from config_loader import load_config


@dataclass
class ShotOptimizationResult:
    """Recommendation returned by the dual-threshold shot budget optimizer."""

    target_reliability: float
    require_ci_lower: bool
    target_met: bool
    optimal_shots: int | None
    achieved_accuracy: float
    accuracy_ci_low: float
    accuracy_ci_high: float
    mean_execution_time_s: float
    explanation: str
    max_false_alarm_rate: float = 0.05
    require_ci_bounds: bool = False
    achieved_detection_rate: float = 0.0
    detection_ci_low: float = 0.0
    detection_ci_high: float = 0.0
    achieved_fpr: float = 0.0
    fpr_ci_low: float = 0.0
    fpr_ci_high: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize optimization output to dictionary."""
        return asdict(self)


def optimize_shot_budget(
    summary_df: pd.DataFrame,
    target_reliability: float | None = None,
    max_false_alarm_rate: float | None = None,
    require_ci_lower: bool = False,
    require_ci_bounds: bool = False,
) -> ShotOptimizationResult:
    """Find the smallest tested shot budget satisfying BOTH:

    1. Detection rate >= target_reliability (default 90%)
    2. False alarm rate (FPR) <= max_false_alarm_rate (default 5%)

    When `require_ci_bounds` (or `require_ci_lower`) is True, enforces:
    - Lower CI bound on detection rate >= target_reliability
    - Upper CI bound on false alarm rate <= max_false_alarm_rate
    """
    cfg = load_config().get("shot_analysis", {})
    target = float(
        target_reliability
        if target_reliability is not None
        else cfg.get("reliability_target", 0.90)
    )
    max_fpr = float(
        max_false_alarm_rate
        if max_false_alarm_rate is not None
        else cfg.get("max_false_alarm_rate", 0.05)
    )
    use_ci = bool(require_ci_bounds or require_ci_lower)

    if not (0.0 < target <= 1.0):
        raise ValueError(f"target_reliability must lie in (0, 1], got {target}.")
    if not (0.0 <= max_fpr <= 1.0):
        raise ValueError(f"max_false_alarm_rate must lie in [0, 1], got {max_fpr}.")

    if summary_df.empty:
        return ShotOptimizationResult(
            target_reliability=target,
            require_ci_lower=use_ci,
            target_met=False,
            optimal_shots=None,
            achieved_accuracy=0.0,
            accuracy_ci_low=0.0,
            accuracy_ci_high=0.0,
            mean_execution_time_s=0.0,
            explanation="No shot experiment data available to optimize.",
            max_false_alarm_rate=max_fpr,
            require_ci_bounds=use_ci,
        )

    ordered = summary_df.sort_values("shots").reset_index(drop=True)

    for _, row in ordered.iterrows():
        det = float(
            row["detection_rate"]
            if "detection_rate" in row and pd.notna(row["detection_rate"])
            else (row["recall"] if "recall" in row and pd.notna(row["recall"]) else row["detection_accuracy"])
        )
        det_low = float(
            row["detection_ci_low"]
            if "detection_ci_low" in row and pd.notna(row["detection_ci_low"])
            else row.get("accuracy_ci_low", det)
        )
        det_high = float(
            row["detection_ci_high"]
            if "detection_ci_high" in row and pd.notna(row["detection_ci_high"])
            else row.get("accuracy_ci_high", det)
        )
        fpr = float(row.get("false_positive_rate", 0.0))
        fpr_low = float(
            row["fpr_ci_low"] if "fpr_ci_low" in row and pd.notna(row["fpr_ci_low"]) else fpr
        )
        fpr_high = float(
            row["fpr_ci_high"] if "fpr_ci_high" in row and pd.notna(row["fpr_ci_high"]) else fpr
        )

        det_ok = (det_low >= target) if use_ci else (det >= target)
        fpr_ok = (fpr_high <= max_fpr) if use_ci else (fpr <= max_fpr)

        if det_ok and fpr_ok:
            opt_shots = int(row["shots"])
            acc = float(row["detection_accuracy"])
            acc_l = float(row.get("accuracy_ci_low", acc))
            acc_h = float(row.get("accuracy_ci_high", acc))
            t_s = float(row.get("mean_execution_time_s", 0.0))
            mode_label = "95% CI bounds" if use_ci else "point estimates"
            return ShotOptimizationResult(
                target_reliability=target,
                require_ci_lower=use_ci,
                target_met=True,
                optimal_shots=opt_shots,
                achieved_accuracy=acc,
                accuracy_ci_low=acc_l,
                accuracy_ci_high=acc_h,
                mean_execution_time_s=t_s,
                explanation=(
                    f"Optimal minimum shot budget ({mode_label}) meeting Detection >= {target:.1%} "
                    f"and FPR <= {max_fpr:.1%} is {opt_shots} shots "
                    f"(Detection={det:.4f} [95% CI {det_low:.4f}, {det_high:.4f}], "
                    f"FPR={fpr:.4f} [95% CI {fpr_low:.4f}, {fpr_high:.4f}], time={t_s:.4f}s)."
                ),
                max_false_alarm_rate=max_fpr,
                require_ci_bounds=use_ci,
                achieved_detection_rate=det,
                detection_ci_low=det_low,
                detection_ci_high=det_high,
                achieved_fpr=fpr,
                fpr_ci_low=fpr_low,
                fpr_ci_high=fpr_high,
            )

    # No shot budget satisfied both criteria -> report honestly without forcing a winner
    det_col = "detection_rate" if "detection_rate" in ordered.columns else "detection_accuracy"
    best_idx = int(ordered[det_col].idxmax())
    best = ordered.loc[best_idx]
    b_det = float(best[det_col])
    b_det_low = float(best.get("detection_ci_low", best.get("accuracy_ci_low", b_det)))
    b_det_high = float(best.get("detection_ci_high", best.get("accuracy_ci_high", b_det)))
    b_fpr = float(best.get("false_positive_rate", 0.0))
    b_fpr_low = float(best.get("fpr_ci_low", b_fpr))
    b_fpr_high = float(best.get("fpr_ci_high", b_fpr))
    mode_label = "95% CI bounds" if use_ci else "point estimates"

    return ShotOptimizationResult(
        target_reliability=target,
        require_ci_lower=use_ci,
        target_met=False,
        optimal_shots=None,
        achieved_accuracy=float(best["detection_accuracy"]),
        accuracy_ci_low=float(best.get("accuracy_ci_low", 0.0)),
        accuracy_ci_high=float(best.get("accuracy_ci_high", 0.0)),
        mean_execution_time_s=float(best.get("mean_execution_time_s", 0.0)),
        explanation=(
            f"NO tested shot budget satisfied BOTH Detection >= {target:.1%} and "
            f"FPR <= {max_fpr:.1%} under {mode_label}. Best observed detection was "
            f"{b_det:.4f} (CI [{b_det_low:.4f}, {b_det_high:.4f}]) with FPR={b_fpr:.4f} "
            f"(CI [{b_fpr_low:.4f}, {b_fpr_high:.4f}]) at {int(best['shots'])} shots."
        ),
        max_false_alarm_rate=max_fpr,
        require_ci_bounds=use_ci,
        achieved_detection_rate=b_det,
        detection_ci_low=b_det_low,
        detection_ci_high=b_det_high,
        achieved_fpr=b_fpr,
        fpr_ci_low=b_fpr_low,
        fpr_ci_high=b_fpr_high,
    )
