"""Accuracy trend and per-operator sensitivity analysis across shot budgets."""

from __future__ import annotations

from typing import Any

import pandas as pd


def analyze_operator_reliability_by_shots(detail_df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-operator detection recall and mean TVD across each shot budget."""
    if detail_df.empty:
        return pd.DataFrame()

    faulty_df = detail_df[detail_df["ground_truth_faulty"] == True]  # noqa: E712
    if faulty_df.empty:
        return pd.DataFrame()

    grouped = (
        faulty_df.groupby(["shots", "operator"], as_index=False)
        .agg(
            evaluations=("predicted_faulty", "count"),
            detected=("predicted_faulty", "sum"),
            mean_tvd=("tvd", "mean"),
            mean_time_s=("execution_time_s", "mean"),
        )
    )
    grouped["detection_rate"] = grouped["detected"] / grouped["evaluations"]
    return grouped.sort_values(["operator", "shots"])


def analyze_diminishing_returns(summary_df: pd.DataFrame) -> dict[str, Any]:
    """Evaluate marginal accuracy gain and runtime overhead as shots increase."""
    if summary_df.empty or len(summary_df) < 2:
        return {
            "marginal_gains": [],
            "largest_budget_is_strictly_best": False,
            "summary": "Insufficient shot budgets to assess marginal trade-offs.",
        }

    ordered = summary_df.sort_values("shots").reset_index(drop=True)
    gains: list[dict[str, Any]] = []
    for i in range(1, len(ordered)):
        prev_row = ordered.iloc[i - 1]
        curr_row = ordered.iloc[i]
        delta_acc = float(curr_row["detection_accuracy"] - prev_row["detection_accuracy"])
        delta_shots = int(curr_row["shots"] - prev_row["shots"])
        delta_time = float(curr_row["mean_execution_time_s"] - prev_row["mean_execution_time_s"])
        gains.append(
            {
                "from_shots": int(prev_row["shots"]),
                "to_shots": int(curr_row["shots"]),
                "delta_accuracy": delta_acc,
                "gain_per_1k_shots": delta_acc / (delta_shots / 1000.0),
                "delta_time_s": delta_time,
            }
        )

    best_idx = int(ordered["detection_accuracy"].idxmax())
    best_shots = int(ordered.loc[best_idx, "shots"])
    max_shots = int(ordered["shots"].max())
    return {
        "marginal_gains": gains,
        "best_accuracy": float(ordered.loc[best_idx, "detection_accuracy"]),
        "best_shots": best_shots,
        "max_shots": max_shots,
        "largest_budget_is_strictly_best": best_shots == max_shots
        and (len(ordered) < 2 or ordered.loc[best_idx, "detection_accuracy"] > ordered.iloc[-2]["detection_accuracy"] + 0.005),
        "summary": (
            f"Peak accuracy {ordered.loc[best_idx, 'detection_accuracy']:.4f} achieved at {best_shots} shots "
            f"(max tested: {max_shots})."
        ),
    }
