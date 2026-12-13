"""CSV and Markdown research report generation from actual experiment results."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config_loader import resolve_path


def export_dataframe_csv(df: pd.DataFrame, output_path: str | Path) -> Path:
    """Export an experiment DataFrame to CSV, ensuring parent directory exists."""
    target = resolve_path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target, index=False)
    return target


def generate_markdown_report(
    mutation_df: pd.DataFrame | None = None,
    shot_df: pd.DataFrame | None = None,
    noise_df: pd.DataFrame | None = None,
    output_path: str | Path | None = None,
) -> str:
    """Generate a structured research summary solely from observed experiment DataFrames."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines: list[str] = [
        "# Quantum Mutation Testing & Noise Analysis Report",
        f"Generated: {now}",
        "",
    ]

    if mutation_df is not None and not mutation_df.empty:
        lines.append("## 1. Mutation Testing Summary")
        total = len(mutation_df)
        killed = int((mutation_df["classification"] == "KILLED").sum())
        survived = int((mutation_df["classification"] == "SURVIVED").sum())
        equiv = int((mutation_df["classification"] == "EQUIVALENT").sum())
        invalid = int((mutation_df["classification"] == "INVALID").sum())
        valid = total - invalid
        denom = valid - equiv
        score = (killed / denom * 100.0) if denom > 0 else 0.0
        lines.extend(
            [
                f"- Total mutants evaluated: {total}",
                f"- Valid: {valid} | Killed: {killed} | Survived: {survived} | Equivalent: {equiv} | Invalid: {invalid}",
                f"- Overall Mutation Score: {score:.2f}%",
                "",
            ]
        )
        if "operator" in mutation_df.columns:
            lines.append("| Operator | Total | Killed | Survived | Equivalent | Score (%) |")
            lines.append("|---|---:|---:|---:|---:|---:|")
            for op, grp in mutation_df.groupby("operator"):
                ot = len(grp)
                ok = int((grp["classification"] == "KILLED").sum())
                os_ = int((grp["classification"] == "SURVIVED").sum())
                oe = int((grp["classification"] == "EQUIVALENT").sum())
                oi = int((grp["classification"] == "INVALID").sum())
                oden = (ot - oi) - oe
                oscore_str = f"{(ok / oden * 100.0):.2f}" if oden > 0 else "N/A"
                lines.append(f"| {op} | {ot} | {ok} | {os_} | {oe} | {oscore_str} |")
            lines.append("")

    if shot_df is not None and not shot_df.empty:
        lines.append("## 2. Shot Budget Analysis Summary")
        lines.append("| Shots | Accuracy | 95% CI | FPR | FNR | Mean Time (s) |")
        lines.append("|---:|---:|---:|---:|---:|---:|")
        for _, row in shot_df.sort_values("shots").iterrows():
            ci_str = f"[{row.get('accuracy_ci_low', 0.0):.3f}, {row.get('accuracy_ci_high', 0.0):.3f}]"
            lines.append(
                f"| {int(row['shots'])} | {row['detection_accuracy']:.4f} | {ci_str} | "
                f"{row['false_positive_rate']:.4f} | {row['false_negative_rate']:.4f} | "
                f"{row['mean_execution_time_s']:.4f} |"
            )
        lines.append("")

    if noise_df is not None and not noise_df.empty:
        lines.append("## 3. Noise Analysis Summary")
        cols = [
            c
            for c in (
                "circuit_name",
                "noise_model",
                "noise_probability",
                "shots",
                "mutation_score",
                "detection_accuracy",
                "false_positive_rate",
                "false_negative_rate",
            )
            if c in noise_df.columns
        ]
        lines.append("| " + " | ".join(cols) + " |")
        lines.append("|" + "|".join(["---"] * len(cols)) + "|")
        for _, row in noise_df.head(50).iterrows():
            vals: list[str] = []
            for c in cols:
                v: Any = row[c]
                vals.append(f"{v:.4f}" if isinstance(v, float) else str(v))
            lines.append("| " + " | ".join(vals) + " |")
        lines.append("")

    report_text = "\n".join(lines)
    if output_path is not None:
        target = resolve_path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(report_text, encoding="utf-8")
    return report_text
