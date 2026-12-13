"""Executable empirical comparison between Muskit adapter and custom MutationEngine."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.report_generator import export_dataframe_csv
from circuits.circuit_loader import SUPPORTED_CIRCUITS, get_expected_distribution, load_circuit
from config_loader import get_logger, resolve_path
from mutation_testing.muskit_comparison import compare_muskit_vs_custom
from reproducibility.experiment_manifest import create_manifest

logger = get_logger("run_muskit_comparison")


def run_muskit_comparison(
    mode: str = "quick",
    seed: int = 42,
) -> pd.DataFrame:
    """Compare Muskit adapter vs. custom MutationEngine across benchmark circuits."""
    num_mutants = 12 if mode == "quick" else 24
    shots = 1000 if mode == "quick" else 2000

    frames = []
    for idx, cname in enumerate(SUPPORTED_CIRCUITS):
        c_kwargs = {"measurement_basis": "X"} if cname == "quantum_teleportation" else {}
        qc = load_circuit(cname, **c_kwargs)
        exp_dist = get_expected_distribution(cname, **c_kwargs)
        df, _ = compare_muskit_vs_custom(
            circuit=qc,
            expected_distribution=exp_dist,
            num_mutants=num_mutants,
            shots=shots,
            seed=seed + idx * 100,
        )
        frames.append(df)

    full_df = pd.concat(frames, ignore_index=True)
    export_dataframe_csv(full_df, "results/muskit_comparison.csv")

    fig_path = resolve_path("results/figures/muskit_vs_custom_comparison.png")
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    circuits = list(SUPPORTED_CIRCUITS)
    x = np.arange(len(circuits))
    w = 0.25

    muskit_raw = [
        float(full_df[(full_df["circuit_name"] == c) & (full_df["framework"].str.startswith("Muskit"))]["mutation_score"].iloc[0])
        for c in circuits
    ]
    muskit_adj = [
        float(full_df[(full_df["circuit_name"] == c) & (full_df["framework"].str.startswith("Muskit"))]["equiv_adjusted_score"].iloc[0])
        for c in circuits
    ]
    custom_sc = [
        float(full_df[(full_df["circuit_name"] == c) & (full_df["framework"].str.startswith("Custom"))]["mutation_score"].iloc[0])
        for c in circuits
    ]

    fig, ax = plt.subplots(figsize=(9.0, 4.8))
    ax.bar(x - w, muskit_raw, w, label="Muskit (Raw - No Equiv Filter)", color="#ff7f0e")
    ax.bar(x, muskit_adj, w, label="Muskit (Equiv-Adjusted)", color="#bcbd22")
    ax.bar(x + w, custom_sc, w, label="Custom 6-Op Framework", color="#2ca02c")
    ax.set_xticks(x)
    ax.set_xticklabels(circuits)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Mutation Score (%)")
    ax.set_title("Muskit Adapter vs. Custom Quantum Testing Framework")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(fig_path, dpi=150)
    plt.close(fig)

    create_manifest(
        experiment_type="muskit_comparison",
        random_seed=seed,
        parameters={"mode": mode, "num_mutants": num_mutants, "shots": shots},
        artifacts=["results/muskit_comparison.csv", str(fig_path)],
    ).save()
    return full_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Muskit vs Custom Comparison")
    parser.add_argument("--mode", choices=["quick", "full"], default="quick")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    run_muskit_comparison(mode=args.mode, seed=args.seed)


if __name__ == "__main__":
    main()
