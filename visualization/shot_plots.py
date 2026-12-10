"""Matplotlib and Plotly visualizations for shot budget and confusion matrix analysis."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from config_loader import resolve_path


def _ensure_fig_path(output_path: str | Path) -> Path:
    target = resolve_path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def plotly_shots_vs_reliability(shot_df: pd.DataFrame) -> go.Figure:
    """Build interactive Plotly chart of shot budget vs. detection accuracy with 95% CI."""
    if shot_df.empty:
        return go.Figure().update_layout(title="Shot Budget vs. Detection Reliability (No Data)")

    ordered = shot_df.sort_values("shots")
    err_plus = ordered["accuracy_ci_high"] - ordered["detection_accuracy"]
    err_minus = ordered["detection_accuracy"] - ordered["accuracy_ci_low"]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ordered["shots"],
            y=ordered["detection_accuracy"],
            mode="lines+markers",
            name="Detection Accuracy",
            error_y=dict(type="data", symmetric=False, array=err_plus, arrayminus=err_minus),
            line=dict(color="#38bdf8", width=3),
            marker=dict(size=8),
        )
    )
    if "false_negative_rate" in ordered.columns:
        fig.add_trace(
            go.Scatter(
                x=ordered["shots"],
                y=ordered["false_negative_rate"],
                mode="lines+markers",
                name="False Negative Rate",
                line=dict(color="#f97316", dash="dash"),
            )
        )
    if "false_positive_rate" in ordered.columns:
        fig.add_trace(
            go.Scatter(
                x=ordered["shots"],
                y=ordered["false_positive_rate"],
                mode="lines+markers",
                name="False Positive Rate",
                line=dict(color="#ef4444", dash="dot"),
            )
        )
    fig.update_layout(
        title="Shot Budget vs. Detection Reliability (with 95% CI)",
        xaxis_title="Measurement Shots",
        yaxis_title="Rate / Accuracy",
        yaxis_range=[-0.02, 1.05],
        template="plotly_dark",
    )
    return fig


def save_shots_vs_reliability_plot(
    shot_df: pd.DataFrame,
    output_path: str | Path = "results/figures/shots_vs_reliability.png",
) -> Path:
    """Save Matplotlib PNG of shot budget vs. detection accuracy with CI error bars."""
    target = _ensure_fig_path(output_path)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    if not shot_df.empty:
        ordered = shot_df.sort_values("shots")
        y = ordered["detection_accuracy"].to_numpy()
        yerr_low = np.maximum(0.0, y - ordered["accuracy_ci_low"].to_numpy())
        yerr_high = np.maximum(0.0, ordered["accuracy_ci_high"].to_numpy() - y)
        ax.errorbar(
            ordered["shots"],
            y,
            yerr=[yerr_low, yerr_high],
            fmt="-o",
            capsize=4,
            label="Detection Accuracy (95% CI)",
            color="#1f77b4",
        )
        if "false_negative_rate" in ordered.columns:
            ax.plot(
                ordered["shots"],
                ordered["false_negative_rate"],
                "--s",
                label="False Negative Rate",
                color="#ff7f0e",
            )
        if "false_positive_rate" in ordered.columns:
            ax.plot(
                ordered["shots"],
                ordered["false_positive_rate"],
                ":^",
                label="False Positive Rate",
                color="#d62728",
            )
    ax.set_ylim(-0.02, 1.05)
    ax.set_xlabel("Shot Budget (shots)")
    ax.set_ylabel("Proportion")
    ax.set_title("Shot Budget vs. Detection Reliability")
    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def plotly_shots_vs_execution_time(shot_df: pd.DataFrame) -> go.Figure:
    """Build interactive Plotly chart of shot budget vs. mean simulation execution time."""
    if shot_df.empty:
        return go.Figure().update_layout(title="Shot Budget vs. Execution Time (No Data)")

    ordered = shot_df.sort_values("shots")
    fig = go.Figure(
        data=[
            go.Scatter(
                x=ordered["shots"],
                y=ordered["mean_execution_time_s"],
                mode="lines+markers",
                name="Mean Execution Time (s)",
                line=dict(color="#a855f7", width=3),
                marker=dict(size=8),
            )
        ]
    )
    fig.update_layout(
        title="Shot Budget vs. Mean Simulation Execution Time",
        xaxis_title="Measurement Shots",
        yaxis_title="Execution Time (seconds)",
        template="plotly_dark",
    )
    return fig


def save_shots_vs_execution_time_plot(
    shot_df: pd.DataFrame,
    output_path: str | Path = "results/figures/shots_vs_execution_time.png",
) -> Path:
    """Save Matplotlib PNG of shot budget vs. mean execution time."""
    target = _ensure_fig_path(output_path)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    if not shot_df.empty:
        ordered = shot_df.sort_values("shots")
        ax.plot(
            ordered["shots"],
            ordered["mean_execution_time_s"],
            "-o",
            color="#9467bd",
            label="Mean Execution Time",
        )
    ax.set_xlabel("Shot Budget (shots)")
    ax.set_ylabel("Execution Time (s)")
    ax.set_title("Shot Budget vs. Execution Time")
    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def plotly_confusion_matrix(tp: int, tn: int, fp: int, fn: int, title: str = "Detection Confusion Matrix") -> go.Figure:
    """Build an interactive Plotly heatmap confusion matrix for detection outcomes."""
    z = [[tp, fn], [fp, tn]]
    labels = [["TP: " + str(tp), "FN: " + str(fn)], ["FP: " + str(fp), "TN: " + str(tn)]]
    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=["Predicted Faulty (Killed)", "Predicted Equivalent (Survived)"],
            y=["Actual Faulty", "Actual Equivalent"],
            text=labels,
            texttemplate="%{text}",
            colorscale="Blues",
        )
    )
    fig.update_layout(title=title, template="plotly_dark")
    return fig


def save_confusion_matrix_plot(
    tp: int,
    tn: int,
    fp: int,
    fn: int,
    output_path: str | Path = "results/figures/confusion_matrix.png",
    title: str = "Mutation Detection Confusion Matrix",
) -> Path:
    """Save a Matplotlib PNG confusion matrix of detection outcomes."""
    target = _ensure_fig_path(output_path)
    matrix = np.array([[tp, fn], [fp, tn]], dtype=int)
    fig, ax = plt.subplots(figsize=(6.2, 5.2))
    im = ax.imshow(matrix, cmap="Blues")
    ax.figure.colorbar(im, ax=ax)

    ax.set_xticks([0, 1])
    ax.set_yticks([0, 1])
    ax.set_xticklabels(["Predicted Faulty", "Predicted Equivalent"])
    ax.set_yticklabels(["Actual Faulty", "Actual Equivalent"])

    cell_names = [["TP", "FN"], ["FP", "TN"]]
    thresh = matrix.max() / 2.0 if matrix.size else 0.0
    for i in range(2):
        for j in range(2):
            color = "white" if matrix[i, j] > thresh else "black"
            ax.text(
                j,
                i,
                f"{cell_names[i][j]}\n{matrix[i, j]}",
                ha="center",
                va="center",
                color=color,
                fontsize=12,
                fontweight="bold",
            )

    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target
