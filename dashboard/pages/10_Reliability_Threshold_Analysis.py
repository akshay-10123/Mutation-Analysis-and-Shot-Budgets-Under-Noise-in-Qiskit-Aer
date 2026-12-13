"""Page 11: Dual-Threshold Reliability & Confidence Bound Shot Analysis."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from circuits.circuit_loader import SUPPORTED_CIRCUITS
from config_loader import load_config, resolve_path
from dashboard.components.charts import apply_research_theme
from shot_analysis.shot_experiment import run_shot_budget_experiment
from shot_analysis.shot_optimizer import optimize_shot_budget
from simulation.noise_models import SUPPORTED_NOISE_MODELS

st.set_page_config(page_title="Reliability Threshold Analysis", page_icon="📏", layout="wide")
apply_research_theme()
cfg = load_config()

st.title("📏 Reliability Threshold Analysis (Detection >= 90% & FPR <= 5%)")
st.caption("Evaluate extended shot budgets [100..20000] under simultaneous detection-rate and false-alarm bounds.")

all_budgets = cfg["simulation"]["available_shot_budgets"]
circuit_name = st.sidebar.selectbox("Circuit", options=list(SUPPORTED_CIRCUITS))
selected_budgets = st.sidebar.multiselect(
    "Shot Budgets",
    options=all_budgets,
    default=[100, 250, 500, 1000, 2000, 5000],
)
trials = st.sidebar.slider("Repeated Trials", min_value=3, max_value=20, value=5)
num_mutants = st.sidebar.slider("Mutants", min_value=4, max_value=20, value=8)
noise_model = st.sidebar.selectbox("Noise Model", options=list(SUPPORTED_NOISE_MODELS))
noise_prob = (
    0.0
    if noise_model == "ideal"
    else st.sidebar.select_slider("Noise Probability", options=cfg["simulation"]["noise_probabilities"], value=0.01)
)
min_det = st.sidebar.slider("Min Detection Rate", min_value=0.70, max_value=0.99, value=0.90, step=0.01)
max_fpr = st.sidebar.slider("Max False Alarm Rate", min_value=0.01, max_value=0.20, value=0.05, step=0.01)
require_ci = st.sidebar.checkbox("Enforce 95% CI Bounds (Lower Det >= target & Upper FPR <= max)", value=True)
seed = st.sidebar.number_input("Seed", min_value=0, value=42, step=1)

if st.button("Run Extended Threshold Analysis", type="primary"):
    if not selected_budgets:
        st.error("Select at least one shot budget.")
    else:
        with st.spinner("Executing multi-trial shot sweep..."):
            s_df, _ = run_shot_budget_experiment(
                circuit_name=circuit_name,
                shot_budgets=selected_budgets,
                num_mutants=int(num_mutants),
                trials=int(trials),
                noise_model=noise_model,
                noise_probability=float(noise_prob),
                seed=int(seed),
            )
            st.session_state["last_rel_df"] = s_df

rel_df = st.session_state.get("last_rel_df")
if rel_df is None:
    cached = resolve_path("results/shot_results.csv")
    if cached.exists() and cached.stat().st_size > 0:
        full_shot = pd.read_csv(cached)
        rel_df = full_shot[full_shot["circuit_name"] == circuit_name]

if rel_df is not None and not rel_df.empty:
    opt_point = optimize_shot_budget(rel_df, target_reliability=min_det, max_false_alarm_rate=max_fpr, require_ci_bounds=False)
    opt_ci = optimize_shot_budget(rel_df, target_reliability=min_det, max_false_alarm_rate=max_fpr, require_ci_bounds=True)

    c1, c2 = st.columns(2)
    with c1:
        st.info(f"**Point Estimate Mode:** {opt_point.explanation}")
    with c2:
        if opt_ci.target_met:
            st.success(f"**Strict 95% CI Bound Mode:** {opt_ci.explanation}")
        else:
            st.warning(f"**Strict 95% CI Bound Mode:** {opt_ci.explanation}")

    ordered = rel_df.sort_values("shots")
    det_col = "detection_rate" if "detection_rate" in ordered.columns else "detection_accuracy"
    det_low = ordered["detection_ci_low"] if "detection_ci_low" in ordered.columns else ordered["accuracy_ci_low"]
    det_high = ordered["detection_ci_high"] if "detection_ci_high" in ordered.columns else ordered["accuracy_ci_high"]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=ordered["shots"],
            y=ordered[det_col],
            mode="lines+markers",
            name="Detection Rate (95% CI)",
            error_y=dict(
                type="data",
                symmetric=False,
                array=det_high - ordered[det_col],
                arrayminus=ordered[det_col] - det_low,
            ),
            line=dict(color="#22c55e", width=3),
        )
    )
    if "fpr_ci_low" in ordered.columns and "fpr_ci_high" in ordered.columns:
        fpr_err = dict(
            type="data",
            symmetric=False,
            array=ordered["fpr_ci_high"] - ordered["false_positive_rate"],
            arrayminus=ordered["false_positive_rate"] - ordered["fpr_ci_low"],
        )
    else:
        fpr_err = None
    fig.add_trace(
        go.Scatter(
            x=ordered["shots"],
            y=ordered["false_positive_rate"],
            mode="lines+markers",
            name="False Alarm Rate (FPR, 95% CI)",
            error_y=fpr_err,
            line=dict(color="#ef4444", width=2, dash="dash"),
        )
    )
    fig.add_hline(y=min_det, line_dash="dot", line_color="#22c55e", annotation_text=f"Detection >= {min_det:.0%}")
    fig.add_hline(y=max_fpr, line_dash="dot", line_color="#ef4444", annotation_text=f"FPR <= {max_fpr:.0%}")
    fig.update_layout(
        title=f"Detection Rate & False Alarm Rate vs. Shot Budget ({circuit_name})",
        xaxis_title="Measurement Shots",
        yaxis_title="Rate",
        yaxis_range=[-0.02, 1.06],
        template="plotly_dark",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(ordered, use_container_width=True, hide_index=True)
