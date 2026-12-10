"""Matplotlib and Plotly visualizations for quantum noise experiments."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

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


def plotly_ideal_vs_noisy_distribution(
    ideal_probs: Mapping[str, float],
    noisy_probs: Mapping[str, float],
    title: str = "Ideal vs. Noisy Measurement Distribution",
) -> go.Figure:
    """Build interactive Plotly bar chart comparing ideal vs. noisy circuit distributions."""
    bitstrings = sorted(set(ideal_probs.keys()) | set(noisy_probs.keys()))
    fig = go.Figure(
        data=[
            go.Bar(
                name="Ideal Simulation",
                x=bitstrings,
                y=[float(ideal_probs.get(b, 0.0)) for b in bitstrings],
                marker_color="#22c55e",
            ),
            go.Bar(
                name="Noisy Simulation",
                x=bitstrings,
                y=[float(noisy_probs.get(b, 0.0)) for b in bitstrings],
                marker_color="#ef4444",
            ),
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


def save_ideal_vs_noisy_distribution_plot(
    ideal_probs: Mapping[str, float],
    noisy_probs: Mapping[str, float],
    output_path: str | Path = "results/figures/ideal_vs_noisy_dist.png",
    title: str = "Ideal vs. Noisy Measurement Distribution",
) -> Path:
    """Save Matplotlib PNG comparing ideal vs. noisy measurement probabilities."""
    target = _ensure_fig_path(output_path)
    bitstrings = sorted(set(ideal_probs.keys()) | set(noisy_probs.keys()))
    x = np.arange(len(bitstrings))
    width = 0.38

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.bar(x - width / 2, [float(ideal_probs.get(b, 0.0)) for b in bitstrings], width, label="Ideal", color="#2ca02c")
    ax.bar(x + width / 2, [float(noisy_probs.get(b, 0.0)) for b in bitstrings], width, label="Noisy", color="#d62728")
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


def plotly_noise_probability_vs_mutation_score(noise_df: pd.DataFrame) -> go.Figure:
    """Build interactive Plotly line chart of noise probability vs. mutation score by model."""
    if noise_df.empty:
        return go.Figure().update_layout(title="Noise Probability vs. Mutation Score (No Data)")

    agg = noise_df.groupby(["noise_model", "noise_probability"], as_index=False)["mutation_score"].mean()
    fig = go.Figure()
    for model, grp in agg.groupby("noise_model"):
        grp_sorted = grp.sort_values("noise_probability")
        fig.add_trace(
            go.Scatter(
                x=grp_sorted["noise_probability"],
                y=grp_sorted["mutation_score"],
                mode="lines+markers",
                name=str(model),
            )
        )
    fig.update_layout(
        title="Noise Probability vs. Mutation Score",
        xaxis_title="Noise Probability (p)",
        yaxis_title="Mutation Score (%)",
        yaxis_range=[0, 108],
        template="plotly_dark",
    )
    return fig


def save_noise_probability_vs_mutation_score_plot(
    noise_df: pd.DataFrame,
    output_path: str | Path = "results/figures/noise_prob_vs_mutation_score.png",
) -> Path:
    """Save Matplotlib PNG of noise probability vs. mutation score."""
    target = _ensure_fig_path(output_path)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    if not noise_df.empty:
        agg = noise_df.groupby(["noise_model", "noise_probability"], as_index=False)["mutation_score"].mean()
        for model, grp in agg.groupby("noise_model"):
            grp_sorted = grp.sort_values("noise_probability")
            ax.plot(grp_sorted["noise_probability"], grp_sorted["mutation_score"], "-o", label=str(model))
        ax.set_ylim(0, 108)
        ax.legend()
    ax.set_xlabel("Noise Probability (p)")
    ax.set_ylabel("Mutation Score (%)")
    ax.set_title("Noise Probability vs. Mutation Score")
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def plotly_noise_model_comparison(noise_df: pd.DataFrame) -> go.Figure:
    """Build interactive Plotly grouped bar chart comparing noise models."""
    if noise_df.empty:
        return go.Figure().update_layout(title="Noise Model Comparison (No Data)")

    agg = noise_df.groupby("noise_model", as_index=False).agg(
        mutation_score=("mutation_score", "mean"),
        detection_accuracy=("detection_accuracy", "mean"),
    )
    fig = go.Figure(
        data=[
            go.Bar(name="Mutation Score (%)", x=agg["noise_model"], y=agg["mutation_score"], marker_color="#38bdf8"),
            go.Bar(
                name="Detection Accuracy (%)",
                x=agg["noise_model"],
                y=agg["detection_accuracy"] * 100.0,
                marker_color="#22c55e",
            ),
        ]
    )
    fig.update_layout(
        title="Noise Model Comparison (Mean Mutation Score & Detection Accuracy)",
        xaxis_title="Noise Model",
        yaxis_title="Percentage (%)",
        yaxis_range=[0, 108],
        barmode="group",
        template="plotly_dark",
    )
    return fig


def save_noise_model_comparison_plot(
    noise_df: pd.DataFrame,
    output_path: str | Path = "results/figures/noise_model_comparison.png",
) -> Path:
    """Save Matplotlib PNG comparing mutation score and accuracy across noise models."""
    target = _ensure_fig_path(output_path)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    if not noise_df.empty:
        agg = noise_df.groupby("noise_model", as_index=False).agg(
            mutation_score=("mutation_score", "mean"),
            detection_accuracy=("detection_accuracy", "mean"),
        )
        x = np.arange(len(agg))
        w = 0.36
        ax.bar(x - w / 2, agg["mutation_score"], w, label="Mutation Score (%)", color="#1f77b4")
        ax.bar(x + w / 2, agg["detection_accuracy"] * 100.0, w, label="Detection Accuracy (%)", color="#2ca02c")
        ax.set_xticks(x)
        ax.set_xticklabels(agg["noise_model"], rotation=15)
        ax.set_ylim(0, 108)
        ax.legend()
    ax.set_xlabel("Noise Model")
    ax.set_ylabel("Percentage (%)")
    ax.set_title("Noise Model Comparison")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def plotly_accuracy_vs_shots_by_noise(noise_df: pd.DataFrame) -> go.Figure:
    """Build interactive Plotly chart of detection accuracy vs. shots across noise levels."""
    if noise_df.empty or "shots" not in noise_df.columns:
        return go.Figure().update_layout(title="Detection Accuracy vs. Shots by Noise Level (No Data)")

    agg = noise_df.groupby(["noise_model", "noise_probability", "shots"], as_index=False)[
        "detection_accuracy"
    ].mean()
    fig = go.Figure()
    for (model, prob), grp in agg.groupby(["noise_model", "noise_probability"]):
        grp_s = grp.sort_values("shots")
        fig.add_trace(
            go.Scatter(
                x=grp_s["shots"],
                y=grp_s["detection_accuracy"],
                mode="lines+markers",
                name=f"{model} (p={prob})",
            )
        )
    fig.update_layout(
        title="Detection Accuracy vs. Shot Count Across Noise Levels",
        xaxis_title="Measurement Shots",
        yaxis_title="Detection Accuracy",
        yaxis_range=[0, 1.05],
        template="plotly_dark",
    )
    return fig


def save_accuracy_vs_shots_by_noise_plot(
    noise_df: pd.DataFrame,
    output_path: str | Path = "results/figures/accuracy_vs_shots_by_noise.png",
) -> Path:
    """Save Matplotlib PNG of detection accuracy vs. shot count for different noise levels."""
    target = _ensure_fig_path(output_path)
    fig, ax = plt.subplots(figsize=(9.0, 5.0))
    if not noise_df.empty and "shots" in noise_df.columns:
        agg = noise_df.groupby(["noise_model", "noise_probability", "shots"], as_index=False)[
            "detection_accuracy"
        ].mean()
        for (model, prob), grp in agg.groupby(["noise_model", "noise_probability"]):
            grp_s = grp.sort_values("shots")
            ax.plot(grp_s["shots"], grp_s["detection_accuracy"], "-o", label=f"{model} (p={prob})")
        ax.set_ylim(0, 1.05)
        ax.legend(fontsize=8, ncol=2)
    ax.set_xlabel("Shot Count")
    ax.set_ylabel("Detection Accuracy")
    ax.set_title("Detection Accuracy vs. Shot Count Under Different Noise Levels")
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target
