"""Page 8: Quito-Style Coverage Analysis (IC, OC, IOC)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from benchmarks.benchmark_loader import get_student_program, list_student_programs
from config_loader import resolve_path
from dashboard.components.charts import apply_research_theme
from test_generation.coverage.coverage_analyzer import (
    QUITO_COMPATIBILITY_LIMITATIONS,
    compare_coverage_vs_baseline,
)

st.set_page_config(page_title="Coverage Analysis", page_icon="📐", layout="wide")
apply_research_theme()

st.title("📐 Quito-Style Quantum Coverage Analysis")
st.caption("Compare Input Coverage (IC), Output Coverage (OC), and Input-Output Coverage (IOC) against single-input baseline.")

with st.expander("Legacy Simula-COMPLEX/quito Compatibility Notes"):
    for k, v in QUITO_COMPATIBILITY_LIMITATIONS.items():
        st.write(f"- **{k}**: {v}")

programs = list_student_programs()
prog_id = st.sidebar.selectbox("Student Program", options=[p.program_id for p in programs])
num_mutants = st.sidebar.slider("Mutants per Input", min_value=3, max_value=16, value=6)
shots_per_input = st.sidebar.select_slider("Shots per Input", options=[100, 250, 500, 1000, 2000], value=500)
seed = st.sidebar.number_input("Seed", min_value=0, value=42, step=1)

if st.button("Run Coverage vs. Baseline Evaluation", type="primary"):
    with st.spinner("Evaluating Baseline, Quito_OC, Quito_IC, and Quito_IOC..."):
        prog = get_student_program(prog_id)
        cov_df = compare_coverage_vs_baseline(
            program=prog,
            num_mutants=int(num_mutants),
            shots_per_input=int(shots_per_input),
            seed=int(seed),
        )
        st.session_state["last_cov_df"] = cov_df

cov_df = st.session_state.get("last_cov_df")
if cov_df is None:
    cached = resolve_path("results/coverage_results.csv")
    if cached.exists() and cached.stat().st_size > 0:
        cov_df = pd.read_csv(cached)

if cov_df is not None and not cov_df.empty:
    agg = cov_df.groupby("strategy", as_index=False)[
        ["mutation_score", "total_shots_cost", "input_coverage", "output_coverage", "input_output_coverage"]
    ].mean()

    fig = go.Figure(
        data=[
            go.Bar(name="Mutation Score (%)", x=agg["strategy"], y=agg["mutation_score"], marker_color="#38bdf8"),
            go.Bar(name="Input Coverage (%)", x=agg["strategy"], y=agg["input_coverage"] * 100, marker_color="#22c55e"),
            go.Bar(name="Output Coverage (%)", x=agg["strategy"], y=agg["output_coverage"] * 100, marker_color="#a855f7"),
            go.Bar(name="IO Coverage (%)", x=agg["strategy"], y=agg["input_output_coverage"] * 100, marker_color="#f97316"),
        ]
    )
    fig.update_layout(
        title="Coverage Criteria & Mutation Detection Score",
        barmode="group",
        yaxis_title="Percentage (%)",
        yaxis_range=[0, 112],
        template="plotly_dark",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(cov_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Coverage Results CSV",
        data=cov_df.to_csv(index=False).encode("utf-8"),
        file_name="coverage_results.csv",
        mime="text/csv",
    )
