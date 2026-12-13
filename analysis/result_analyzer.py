"""Result aggregation and comparative analysis across mutation, shot, and noise runs."""

from __future__ import annotations

from typing import Any

import pandas as pd


def summarize_mutation_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Aggregate mutation evaluation dataframe by operator and classification."""
    if df.empty:
        return {
            "total_mutants": 0,
            "valid_mutants": 0,
            "killed": 0,
            "survived": 0,
            "invalid": 0,
            "equivalent": 0,
            "mutation_score": 0.0,
            "by_operator": pd.DataFrame(),
        }

    total = len(df)
    invalid = int((df["classification"] == "INVALID").sum())
    killed = int((df["classification"] == "KILLED").sum())
    survived = int((df["classification"] == "SURVIVED").sum())
    equivalent = int((df["classification"] == "EQUIVALENT").sum())
    valid = total - invalid
    denom = valid - equivalent
    score = float((killed / denom) * 100.0) if denom > 0 else 0.0

    rows = []
    for op, grp in df.groupby("operator"):
        g_tot = len(grp)
        g_inv = int((grp["classification"] == "INVALID").sum())
        g_kil = int((grp["classification"] == "KILLED").sum())
        g_sur = int((grp["classification"] == "SURVIVED").sum())
        g_equ = int((grp["classification"] == "EQUIVALENT").sum())
        g_val = g_tot - g_inv
        g_den = g_val - g_equ
        op_score = float((g_kil / g_den) * 100.0) if g_den > 0 else None
        rows.append(
            {
                "operator": op,
                "total": g_tot,
                "valid": g_val,
                "killed": g_kil,
                "survived": g_sur,
                "invalid": g_inv,
                "equivalent": g_equ,
                "mutation_score": op_score,
                "mutation_score_display": f"{op_score:.2f}%" if op_score is not None else "N/A",
                "mean_tvd": float(grp["tvd"].mean()),
            }
        )

    return {
        "total_mutants": total,
        "valid_mutants": valid,
        "killed": killed,
        "survived": survived,
        "invalid": invalid,
        "equivalent": equivalent,
        "mutation_score": score,
        "by_operator": pd.DataFrame(rows).sort_values("mutation_score", ascending=False),
    }


def summarize_shot_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Compute shot-budget summary statistics from a shot analysis dataframe."""
    if df.empty:
        return pd.DataFrame()
    cols = [
        c
        for c in (
            "shots",
            "detection_accuracy",
            "accuracy_ci_low",
            "accuracy_ci_high",
            "false_positive_rate",
            "false_negative_rate",
            "mean_execution_time_s",
            "shot_efficiency",
        )
        if c in df.columns
    ]
    return df[cols].sort_values("shots")


def summarize_noise_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate noise experiment results by noise model and probability."""
    if df.empty:
        return pd.DataFrame()
    group_cols = [c for c in ("noise_model", "noise_probability", "shots") if c in df.columns]
    agg_spec: dict[str, str] = {}
    if "mutation_score" in df.columns:
        agg_spec["mutation_score"] = "mean"
    if "detection_accuracy" in df.columns:
        agg_spec["detection_accuracy"] = "mean"
    if "false_positive_rate" in df.columns:
        agg_spec["false_positive_rate"] = "mean"
    if "false_negative_rate" in df.columns:
        agg_spec["false_negative_rate"] = "mean"
    if "mean_tvd" in df.columns:
        agg_spec["mean_tvd"] = "mean"
    if not group_cols or not agg_spec:
        return df
    return df.groupby(group_cols, as_index=False).agg(agg_spec)
