"""Page 9: Muskit Adapter vs. Custom Mutation Engine Comparison."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from circuits.circuit_loader import SUPPORTED_CIRCUITS, get_expected_distribution, load_circuit
from config_loader import resolve_path
from dashboard.components.charts import apply_research_theme
from mutation_testing.muskit_adapter import check_muskit_compatibility
from mutation_testing.muskit_comparison import compare_muskit_vs_custom

st.set_page_config(page_title="Muskit Comparison", page_icon="⚖️", layout="wide")
apply_research_theme()

st.title("⚖️ Muskit vs. Custom Framework Comparison")
st.caption("Compare legacy Simula-COMPLEX/muskit (via Qiskit 2.x adapter) against our 6-operator framework.")

compat = check_muskit_compatibility()
with st.expander("Muskit Legacy Environment Compatibility Assessment", expanded=True):
    st.write(f"- **Legacy Pin:** Python `{compat.legacy_python}`, Qiskit `{compat.legacy_qiskit}`")
    st.write(f"- **Current Environment:** Python `{compat.current_python}`, Qiskit `{compat.current_qiskit}`")
    st.write(f"- **Native Execution Supported:** `{compat.native_execution_supported}`")
    for issue in compat.breaking_incompatibilities:
        st.write(f"  - {issue}")
    st.info(compat.adapter_strategy)

circuit_name = st.sidebar.selectbox("Circuit", options=list(SUPPORTED_CIRCUITS))
num_mutants = st.sidebar.slider("Mutants per Framework", min_value=4, max_value=24, value=12)
shots = st.sidebar.select_slider("Shots", options=[250, 500, 1000, 2000], value=1000)
seed = st.sidebar.number_input("Seed", min_value=0, value=42, step=1)

if st.button("Run Muskit vs. Custom Comparison", type="primary"):
    with st.spinner("Running Muskit adapter and custom MutationEngine..."):
        c_kwargs = {"measurement_basis": "X"} if circuit_name == "quantum_teleportation" else {}
        qc = load_circuit(circuit_name, **c_kwargs)
        exp_dist = get_expected_distribution(circuit_name, **c_kwargs)
        cmp_df, _ = compare_muskit_vs_custom(
            circuit=qc,
            expected_distribution=exp_dist,
            num_mutants=int(num_mutants),
            shots=int(shots),
            seed=int(seed),
        )
        st.session_state["last_muskit_df"] = cmp_df

cmp_df = st.session_state.get("last_muskit_df")
if cmp_df is None:
    cached = resolve_path("results/muskit_comparison.csv")
    if cached.exists() and cached.stat().st_size > 0:
        cmp_df = pd.read_csv(cached)

if cmp_df is not None and not cmp_df.empty:
    fig = go.Figure(
        data=[
            go.Bar(
                name="Reported Mutation Score (%)",
                x=cmp_df["circuit_name"] + " | " + cmp_df["framework"],
                y=cmp_df["mutation_score"],
                marker_color="#f97316",
            ),
            go.Bar(
                name="Equiv-Adjusted Score (%)",
                x=cmp_df["circuit_name"] + " | " + cmp_df["framework"],
                y=cmp_df["equiv_adjusted_score"],
                marker_color="#22c55e",
            ),
        ]
    )
    fig.update_layout(
        title="Muskit Adapter vs. Custom Framework Mutation Score",
        barmode="group",
        yaxis_title="Score (%)",
        yaxis_range=[0, 112],
        template="plotly_dark",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(cmp_df, use_container_width=True, hide_index=True)
