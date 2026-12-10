"""Page 4: Shot Budget Reliability & Trade-off Analysis."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from circuits.circuit_loader import SUPPORTED_CIRCUITS
from config_loader import load_config
from dashboard.components.charts import apply_research_theme
from database.db_manager import DatabaseManager
from mutation_testing.mutation_operators import SUPPORTED_OPERATORS
from shot_analysis.accuracy_analyzer import (
    analyze_diminishing_returns,
    analyze_operator_reliability_by_shots,
)
from shot_analysis.shot_experiment import run_shot_budget_experiment
from shot_analysis.shot_optimizer import optimize_shot_budget
from simulation.noise_models import SUPPORTED_NOISE_MODELS
from visualization.shot_plots import (
    plotly_confusion_matrix,
    plotly_shots_vs_execution_time,
    plotly_shots_vs_reliability,
)

st.set_page_config(page_title="Shot Budget Analysis", page_icon="🎯", layout="wide")
apply_research_theme()
cfg = load_config()
db = DatabaseManager()

st.title("🎯 Shot Budget Analysis")
st.caption("Evaluate detection accuracy, FPR/FNR, runtime cost, and confidence intervals across shot budgets.")

with st.sidebar:
    circuit_name = st.selectbox("Circuit", options=list(SUPPORTED_CIRCUITS))
    selected_ops = st.multiselect(
        "Mutation Operators",
        options=list(SUPPORTED_OPERATORS),
        default=list(SUPPORTED_OPERATORS),
    )
    shot_budgets = st.multiselect(
        "Shot Budgets",
        options=cfg["simulation"]["available_shot_budgets"],
        default=cfg["simulation"]["available_shot_budgets"],
    )
    num_mutants = st.slider("Mutants per Run", min_value=3, max_value=24, value=8)
    trials = st.slider("Repeated Trials per Shot Budget", min_value=2, max_value=20, value=5)
    noise_model = st.selectbox("Noise Model", options=list(SUPPORTED_NOISE_MODELS))
    noise_prob = (
        0.0
        if noise_model == "ideal"
        else st.select_slider(
            "Noise Probability",
            options=cfg["simulation"]["noise_probabilities"],
            value=cfg["simulation"]["default_noise_probability"],
        )
    )
    target_rel = st.slider("Target Detection Reliability", min_value=0.50, max_value=0.99, value=float(cfg["shot_analysis"]["reliability_target"]), step=0.01)
    require_ci = st.checkbox("Require Lower 95% CI >= Target", value=False)
    seed = st.number_input("Seed", min_value=0, value=int(cfg["project"]["random_seed"]), step=1)
    save_to_db = st.checkbox("Save Shot Results to SQLite", value=True)

if st.button("Run Shot Budget Experiment", type="primary"):
    if not selected_ops or not shot_budgets:
        st.error("Select at least one operator and one shot budget.")
    else:
        with st.spinner("Executing repeated Qiskit Aer shot-budget trials..."):
            summary_df, detail_df = run_shot_budget_experiment(
                circuit_name=circuit_name,
                shot_budgets=shot_budgets,
                operators=selected_ops,
                num_mutants=int(num_mutants),
                trials=int(trials),
                noise_model=noise_model,
                noise_probability=float(noise_prob),
                seed=int(seed),
            )
            opt_res = optimize_shot_budget(
                summary_df,
                target_reliability=float(target_rel),
                require_ci_lower=require_ci,
            )
            st.session_state["last_shot_summary"] = summary_df
            st.session_state["last_shot_detail"] = detail_df
            st.session_state["last_shot_opt"] = opt_res

            if save_to_db:
                records = []
                for _, row in summary_df.iterrows():
                    records.append(
                        {
                            "experiment_id": f"SHOT_{circuit_name}_{int(row['shots'])}_{noise_model}_{noise_prob}_{trials}_{seed}",
                            "experiment_type": "shot_analysis",
                            "circuit_name": circuit_name,
                            "mutation_type": ",".join(selected_ops),
                            "mutant_id": f"ALL_{num_mutants}",
                            "shot_count": int(row["shots"]),
                            "noise_model": noise_model,
                            "noise_probability": float(noise_prob),
                            "random_seed": int(seed),
                            "test_outcome": "TARGET_MET" if opt_res.target_met and int(row["shots"]) == opt_res.optimal_shots else "EVALUATED",
                            "mutation_classification": "AGGREGATE",
                            "mutation_score": 0.0,
                            "detection_accuracy": float(row["detection_accuracy"]),
                            "execution_time": float(row["mean_execution_time_s"]),
                            "statistical_results": {
                                "ci_low": float(row["accuracy_ci_low"]),
                                "ci_high": float(row["accuracy_ci_high"]),
                                "fpr": float(row["false_positive_rate"]),
                                "fnr": float(row["false_negative_rate"]),
                                "tp": int(row["tp"]),
                                "tn": int(row["tn"]),
                                "fp": int(row["fp"]),
                                "fn": int(row["fn"]),
                            },
                        }
                    )
                db.save_experiments_batch(records, on_duplicate="skip")

summary_df = st.session_state.get("last_shot_summary")
detail_df = st.session_state.get("last_shot_detail")
opt_res = st.session_state.get("last_shot_opt")

if summary_df is not None and not summary_df.empty:
    if opt_res is not None:
        if opt_res.target_met:
            st.success(opt_res.explanation)
        else:
            st.warning(opt_res.explanation)

    tradeoff = analyze_diminishing_returns(summary_df)
    st.info(tradeoff["summary"])

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(plotly_shots_vs_reliability(summary_df), use_container_width=True)
    with c2:
        st.plotly_chart(plotly_shots_vs_execution_time(summary_df), use_container_width=True)

    st.subheader("Shot Budget Summary Table")
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    sel_shot = st.selectbox("Inspect Confusion Matrix for Shot Budget", options=sorted(summary_df["shots"].tolist()))
    row_cm = summary_df[summary_df["shots"] == sel_shot].iloc[0]
    cm_col, op_col = st.columns([1, 2])
    with cm_col:
        st.plotly_chart(
            plotly_confusion_matrix(
                int(row_cm["tp"]),
                int(row_cm["tn"]),
                int(row_cm["fp"]),
                int(row_cm["fn"]),
                title=f"Confusion Matrix (shots={sel_shot})",
            ),
            use_container_width=True,
        )
    with op_col:
        if detail_df is not None and not detail_df.empty:
            op_rel = analyze_operator_reliability_by_shots(detail_df)
            st.subheader("Per-Operator Detection Rate Across Shot Budgets")
            st.dataframe(op_rel, use_container_width=True, hide_index=True)

    st.download_button(
        "Download Shot Analysis CSV",
        data=summary_df.to_csv(index=False).encode("utf-8"),
        file_name=f"shot_analysis_{summary_df.iloc[0]['circuit_name']}.csv",
        mime="text/csv",
    )
