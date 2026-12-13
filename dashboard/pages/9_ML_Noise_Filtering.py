"""Page 10: ML-Based Noise Filtering vs. Statistical Oracle."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config_loader import resolve_path
from dashboard.components.charts import apply_research_theme
from ml_noise_filter.dataset_generator import generate_ml_dataset
from ml_noise_filter.model_evaluator import evaluate_ml_vs_oracle
from ml_noise_filter.model_trainer import train_models

st.set_page_config(page_title="ML Noise Filtering", page_icon="🤖", layout="wide")
apply_research_theme()

st.title("🤖 ML-Based Noise Filtering vs. Statistical Oracle")
st.caption(
    "Trains Logistic Regression, Random Forest, and Gradient Boosting with strict circuit/mutant group "
    "splits to distinguish hardware noise from actual bugs without silently discarding anomalies."
)

mutants_per_circ = st.sidebar.slider("Mutants per Circuit", min_value=4, max_value=14, value=8)
control_reps = st.sidebar.slider("Control Repeats", min_value=2, max_value=8, value=4)
fault_thresh = st.sidebar.slider("Fault Decision Threshold", min_value=0.1, max_value=0.9, value=0.5, step=0.05)
seed = st.sidebar.number_input("Seed", min_value=0, value=42, step=1)

if st.button("Generate Dataset, Train Models & Compare", type="primary"):
    with st.spinner("Generating 4-regime Qiskit Aer dataset & training ML classifiers..."):
        ds = generate_ml_dataset(
            shot_budgets=[250, 500, 1000],
            mutants_per_circuit=int(mutants_per_circ),
            control_repeats=int(control_reps),
            seed=int(seed),
        )
        bundles = train_models(ds, test_size=0.30, seed=int(seed))
        eval_df = evaluate_ml_vs_oracle(bundles, fault_threshold=float(fault_thresh))
        st.session_state["last_ml_ds"] = ds
        st.session_state["last_ml_eval"] = eval_df

eval_df = st.session_state.get("last_ml_eval")
if eval_df is None:
    cached = resolve_path("results/ml_filter_results.csv")
    if cached.exists() and cached.stat().st_size > 0:
        eval_df = pd.read_csv(cached)

if eval_df is not None and not eval_df.empty:
    subset_choice = st.radio("Evaluation Subset", options=sorted(eval_df["subset"].unique().tolist()), horizontal=True)
    sub_df = eval_df[eval_df["subset"] == subset_choice]

    fig = go.Figure(
        data=[
            go.Bar(name="Detection Rate", x=sub_df["method"], y=sub_df["detection_rate"], marker_color="#22c55e"),
            go.Bar(name="False Alarm Rate", x=sub_df["method"], y=sub_df["false_alarm_rate"], marker_color="#ef4444"),
            go.Bar(name="F1 Score", x=sub_df["method"], y=sub_df["f1_score"], marker_color="#38bdf8"),
        ]
    )
    fig.update_layout(
        title=f"ML Classifiers vs. Statistical Oracle ({subset_choice})",
        barmode="group",
        yaxis_range=[0, 1.08],
        template="plotly_dark",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(eval_df, use_container_width=True, hide_index=True)

    st.download_button(
        "Download ML Benchmark CSV",
        data=eval_df.to_csv(index=False).encode("utf-8"),
        file_name="ml_filter_results.csv",
        mime="text/csv",
    )
