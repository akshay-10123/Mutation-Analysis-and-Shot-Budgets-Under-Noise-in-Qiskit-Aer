"""Matplotlib and Plotly visualizations for quantum mutation testing results."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from config_loader import resolve_path
from mutation_testing.mutation_operators import SUPPORTED_OPERATORS


def _ensure_fig_path(output_path: str | Path) -> Path:
    target = resolve_path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def plotly_original_vs_mutated(
    orig_probs: Mapping[str, float],
    mut_probs: Mapping[str, float],
    title: str = "Original vs. Mutated Measurement Distribution",
) -> go.Figure:
    """Build an interactive Plotly comparison of original and mutated distributions."""
    bitstrings = sorted(set(orig_probs.keys()) | set(mut_probs.keys()))
    orig_vals = [float(orig_probs.get(b, 0.0)) for b in bitstrings]
    mut_vals = [float(mut_probs.get(b, 0.0)) for b in bitstrings]

    fig = go.Figure(
        data=[
            go.Bar(name="Original Circuit", x=bitstrings, y=orig_vals, marker_color="#38bdf8"),
            go.Bar(name="Mutated Circuit", x=bitstrings, y=mut_vals, marker_color="#f97316"),
        ]
    )
    fig.update_layout(
        title=title,
        xaxis_title="Measurement Bitstring",
        yaxis_title="Probability",
        yaxis_range=[0, 1.05],
        barmode="group",
        template="plotly_dark",
    )
    return fig


def save_original_vs_mutated_plot(
    orig_probs: Mapping[str, float],
    mut_probs: Mapping[str, float],
    output_path: str | Path = "results/figures/original_vs_mutated_dist.png",
    title: str = "Original vs. Mutated Measurement Distribution",
) -> Path:
    """Save a Matplotlib PNG comparing original and mutated measurement probabilities."""
    target = _ensure_fig_path(output_path)
    bitstrings = sorted(set(orig_probs.keys()) | set(mut_probs.keys()))
    x = np.arange(len(bitstrings))
    width = 0.38
    orig_vals = [float(orig_probs.get(b, 0.0)) for b in bitstrings]
    mut_vals = [float(mut_probs.get(b, 0.0)) for b in bitstrings]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.bar(x - width / 2, orig_vals, width, label="Original Circuit", color="#1f77b4")
    ax.bar(x + width / 2, mut_vals, width, label="Mutated Circuit", color="#ff7f0e")
    ax.set_xticks(x)
    ax.set_xticklabels(bitstrings, rotation=45 if len(bitstrings) > 8 else 0)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Measurement Bitstring")
    ax.set_ylabel("Probability")
    ax.set_title(title)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def compute_operator_score_rows(
    mutation_df: pd.DataFrame,
    operators: Sequence[str] | None = None,
) -> list[dict[str, object]]:
    """Compute per-operator mutation score rows, marking non-eligible operators as N/A."""
    present_ops = set(mutation_df["operator"].astype(str).unique()) if not mutation_df.empty else set()
    ordered_ops = list(operators) if operators is not None else list(SUPPORTED_OPERATORS)
    for op in sorted(present_ops):
        if op not in ordered_ops:
            ordered_ops.append(op)

    rows: list[dict[str, object]] = []
    for op in ordered_ops:
        grp = mutation_df[mutation_df["operator"] == op] if not mutation_df.empty else pd.DataFrame()
        if grp.empty:
            rows.append(
                {
                    "operator": op,
                    "mutation_score": None,
                    "display_value": 0.0,
                    "label": "N/A",
                    "killed": 0,
                    "valid": 0,
                    "equivalent": 0,
                    "eligible": False,
                }
            )
            continue

        valid = int((grp["classification"] != "INVALID").sum())
        killed = int((grp["classification"] == "KILLED").sum())
        equiv = int((grp["classification"] == "EQUIVALENT").sum())
        denom = valid - equiv
        if denom <= 0:
            rows.append(
                {
                    "operator": op,
                    "mutation_score": None,
                    "display_value": 0.0,
                    "label": "N/A",
                    "killed": killed,
                    "valid": valid,
                    "equivalent": equiv,
                    "eligible": False,
                }
            )
        else:
            score = float((killed / denom) * 100.0)
            rows.append(
                {
                    "operator": op,
                    "mutation_score": score,
                    "display_value": score,
                    "label": f"{score:.1f}%",
                    "killed": killed,
                    "valid": valid,
                    "equivalent": equiv,
                    "eligible": True,
                }
            )
    return rows


def plotly_mutation_score_by_operator(
    mutation_df: pd.DataFrame,
    operators: Sequence[str] | None = None,
) -> go.Figure:
    """Build an interactive Plotly bar chart of mutation score by mutation operator."""
    if mutation_df.empty:
        return go.Figure().update_layout(title="Mutation Score by Operator (No Data)")

    rows = compute_operator_score_rows(mutation_df, operators=operators)
    op_df = pd.DataFrame(rows).sort_values(
        by=["eligible", "display_value"],
        ascending=[False, False],
    )
    colors = ["#22c55e" if elig else "#64748b" for elig in op_df["eligible"]]

    fig = go.Figure(
        data=[
            go.Bar(
                x=op_df["operator"],
                y=op_df["display_value"],
                text=op_df["label"],
                textposition="outside",
                marker_color=colors,
                customdata=op_df[["killed", "valid", "equivalent"]].to_numpy(),
                hovertemplate=(
                    "Operator: %{x}<br>"
                    "Score: %{text}<br>"
                    "Killed: %{customdata[0]} / Valid: %{customdata[1]} (Equiv: %{customdata[2]})"
                    "<extra></extra>"
                ),
            )
        ]
    )
    fig.update_layout(
        title="Mutation Score by Mutation Operator",
        xaxis_title="Mutation Operator",
        yaxis_title="Mutation Score (%)",
        yaxis_range=[0, 114],
        template="plotly_dark",
    )
    return fig


def save_mutation_score_by_operator_plot(
    mutation_df: pd.DataFrame,
    output_path: str | Path = "results/figures/mutation_score_by_operator.png",
    operators: Sequence[str] | None = None,
) -> Path:
    """Save a Matplotlib PNG showing mutation score (%) per mutation operator (or N/A)."""
    target = _ensure_fig_path(output_path)
    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    if not mutation_df.empty:
        rows = compute_operator_score_rows(mutation_df, operators=operators)
        op_df = pd.DataFrame(rows).sort_values(
            by=["eligible", "display_value"],
            ascending=[False, False],
        )
        ops = op_df["operator"].tolist()
        vals = op_df["display_value"].tolist()
        labels = op_df["label"].tolist()
        colors = ["#2ca02c" if elig else "#94a3b8" for elig in op_df["eligible"]]

        bars = ax.bar(ops, vals, color=colors)
        for bar, label, val in zip(bars, labels, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val + 2.0,
                label,
                ha="center",
                va="bottom",
                fontsize=9,
                fontweight="bold" if label != "N/A" else "normal",
                color="#111827" if label != "N/A" else "#475569",
            )
        ax.set_ylim(0, 115)
        ax.tick_params(axis="x", rotation=20)
    ax.set_xlabel("Mutation Operator")
    ax.set_ylabel("Mutation Score (%)")
    ax.set_title("Mutation Score by Mutation Operator")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def plotly_killed_vs_survived(mutation_df: pd.DataFrame) -> go.Figure:
    """Build an interactive Plotly breakdown of KILLED, SURVIVED, EQUIVALENT, INVALID mutants."""
    if mutation_df.empty:
        return go.Figure().update_layout(title="Mutant Classification Breakdown (No Data)")

    counts = mutation_df["classification"].value_counts()
    categories = ["KILLED", "SURVIVED", "EQUIVALENT", "INVALID"]
    colors = ["#22c55e", "#ef4444", "#eab308", "#94a3b8"]
    values = [int(counts.get(cat, 0)) for cat in categories]

    fig = go.Figure(
        data=[
            go.Bar(
                x=categories,
                y=values,
                marker_color=colors,
                text=values,
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title="Killed vs. Survived Mutant Classification",
        xaxis_title="Classification",
        yaxis_title="Number of Mutants",
        template="plotly_dark",
    )
    return fig


def save_killed_vs_survived_plot(
    mutation_df: pd.DataFrame,
    output_path: str | Path = "results/figures/killed_vs_survived.png",
) -> Path:
    """Save a Matplotlib PNG showing mutant classification counts."""
    target = _ensure_fig_path(output_path)
    counts = mutation_df["classification"].value_counts() if not mutation_df.empty else {}
    categories = ["KILLED", "SURVIVED", "EQUIVALENT", "INVALID"]
    colors = ["#2ca02c", "#d62728", "#bcbd22", "#7f7f7f"]
    values = [int(counts.get(cat, 0)) for cat in categories]

    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    bars = ax.bar(categories, values, color=colors)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.1, str(val), ha="center")
    ax.set_xlabel("Mutant Classification")
    ax.set_ylabel("Count")
    ax.set_title("Killed vs. Survived Mutants")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target
