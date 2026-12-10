"""Page 2: Interactive Quantum Circuit Explorer & Ideal/Noisy Simulation."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from circuits.circuit_loader import (
    SUPPORTED_CIRCUITS,
    get_circuit_metadata,
    load_circuit,
)
from config_loader import load_config
from dashboard.components.charts import apply_research_theme
from simulation.noise_models import SUPPORTED_NOISE_MODELS, get_noise_model_info
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle
from visualization.noise_plots import plotly_ideal_vs_noisy_distribution

st.set_page_config(page_title="Circuit Explorer", page_icon="🔬", layout="wide")
apply_research_theme()
cfg = load_config()

st.title("🔬 Circuit Explorer")
st.caption("Inspect quantum circuit topology, run ideal and noisy Qiskit Aer simulations, and validate distributions.")

with st.sidebar:
    circuit_name = st.selectbox("Quantum Circuit", options=list(SUPPORTED_CIRCUITS))
    shots = st.select_slider(
        "Measurement Shots",
        options=cfg["simulation"]["available_shot_budgets"],
        value=cfg["simulation"]["default_shots"],
    )
    noise_model = st.selectbox(
        "Noise Model",
        options=[m for m in SUPPORTED_NOISE_MODELS if m != "ideal"],
    )
    noise_prob = st.select_slider(
        "Noise Probability",
        options=cfg["simulation"]["noise_probabilities"],
        value=cfg["simulation"]["default_noise_probability"],
    )
    seed = st.number_input("Random Seed", min_value=0, value=int(cfg["project"]["random_seed"]), step=1)

    circuit_kwargs = {}
    if circuit_name == "quantum_teleportation":
        basis = st.selectbox("Teleportation Measurement Basis", options=["Z", "X", "Y", "INVERSE"])
        circuit_kwargs["measurement_basis"] = basis

qc = load_circuit(circuit_name, **circuit_kwargs)
meta = get_circuit_metadata(circuit_name, **circuit_kwargs)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Qubits", meta["num_qubits"])
m2.metric("Classical Bits", meta["num_clbits"])
m3.metric("Circuit Depth", meta["depth"])
m4.metric("Total Operations", sum(meta["gate_counts"].values()))

col_left, col_right = st.columns([3, 2])
with col_left:
    st.subheader("Circuit Diagram")
    st.code(str(qc.draw(output="text")), language="text")
with col_right:
    st.subheader("Circuit Metadata & Gate Counts")
    st.write(meta["description"])
    st.caption(f"Bitstring Ordering: `{meta['bitstring_order']}`")
    gate_df = pd.DataFrame(
        [{"Gate": k, "Count": v} for k, v in meta["gate_counts"].items()]
    )
    st.dataframe(gate_df, use_container_width=True, hide_index=True)

st.divider()
noise_info = get_noise_model_info(noise_model)
st.info(f"**{noise_info['display_name']}**: {noise_info['physical_interpretation']} ({noise_info['parameter_meaning']})")

if st.button("Run Ideal & Noisy Simulation", type="primary"):
    with st.spinner("Executing Qiskit Aer simulations..."):
        ideal_res = run_simulation(qc, shots=shots, noise_model="ideal", seed=int(seed))
        noisy_res = run_simulation(
            qc,
            shots=shots,
            noise_model=noise_model,
            noise_probability=float(noise_prob),
            seed=int(seed),
        )
        oracle = QuantumTestOracle(alpha=cfg["test_oracle"]["significance_level"], seed=int(seed))
        ideal_eval = oracle.evaluate_against_expected(
            ideal_res.counts, meta["expected_distribution"], seed=int(seed)
        )
        noisy_vs_ideal = oracle.compare_executions(
            ideal_res.counts, noisy_res.counts, seed=int(seed)
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Ideal Oracle Status", ideal_eval.status)
    c2.metric("Ideal TVD vs Theory", f"{ideal_eval.tvd:.4f}")
    c3.metric("Noisy vs Ideal TVD", f"{noisy_vs_ideal.tvd:.4f}")
    c4.metric("Noisy Exec Time", f"{noisy_res.execution_time_s:.4f}s")

    fig = plotly_ideal_vs_noisy_distribution(
        ideal_res.probabilities,
        noisy_res.probabilities,
        title=f"{meta['display_name']}: Ideal vs. {noise_model} (p={noise_prob}, shots={shots})",
    )
    st.plotly_chart(fig, use_container_width=True)

    counts_rows = []
    for b in sorted(meta["expected_distribution"].keys()):
        counts_rows.append(
            {
                "Bitstring": b,
                "Expected Prob": round(meta["expected_distribution"][b], 4),
                "Ideal Counts": ideal_res.counts.get(b, 0),
                "Ideal Prob": round(ideal_res.probabilities.get(b, 0.0), 4),
                "Noisy Counts": noisy_res.counts.get(b, 0),
                "Noisy Prob": round(noisy_res.probabilities.get(b, 0.0), 4),
            }
        )
    st.dataframe(pd.DataFrame(counts_rows), use_container_width=True, hide_index=True)
