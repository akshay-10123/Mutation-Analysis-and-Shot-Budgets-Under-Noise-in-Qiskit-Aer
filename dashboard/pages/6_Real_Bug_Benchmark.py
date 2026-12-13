"""Page 7: Real-Bug Benchmark (Bugs4Q) & 10 Student Quantum Programs."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from benchmarks.benchmark_loader import (
    get_bugs4q_case_source,
    list_student_programs,
    load_bugs4q_metadata,
)
from benchmarks.bugs4q.runner import run_all_bugs4q_verifications
from config_loader import resolve_path
from dashboard.components.charts import apply_research_theme
from reproducibility.environment_manager import HistoricalEnvManager
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle

st.set_page_config(page_title="Real Bug Benchmark", page_icon="🐞", layout="wide")
apply_research_theme()

st.title("🐞 Real-Bug Benchmark (Bugs4Q) & 10 Student Programs")
st.caption("Reproduce real Qiskit defects across modern and isolated historical environments, and inspect 10 student algorithms.")

tab_b4q, tab_stu = st.tabs(["Bugs4Q (20 Real Bugs)", "10 Student Quantum Programs"])

with tab_b4q:
    meta_df = load_bugs4q_metadata()
    hist_mgr = HistoricalEnvManager()
    hist_ready = hist_mgr.get_python_executable("qiskit_0_45") is not None
    st.info(
        f"Loaded **{len(meta_df)}** curated Bugs4Q entries. "
        f"Historical isolated `qiskit==0.45.3` env provisioned: **{hist_ready}**."
    )

    cached_csv = resolve_path("results/bugs4q_results.csv")
    if st.button("Execute & Verify All 20 Bugs4Q Cases", type="primary"):
        with st.spinner("Running buggy and fixed scripts across modern & historical environments..."):
            b4q_res = run_all_bugs4q_verifications(meta_df, prefer_recommended_env=True)
            b4q_res.to_csv(cached_csv, index=False)
            st.session_state["b4q_results"] = b4q_res

    b4q_df = st.session_state.get("b4q_results")
    if b4q_df is None and cached_csv.exists() and cached_csv.stat().st_size > 0:
        b4q_df = pd.read_csv(cached_csv)

    if b4q_df is not None and not b4q_df.empty:
        counts = b4q_df["reproduction_status"].value_counts()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Bugs4Q Cases", len(b4q_df))
        c2.metric("Reproduced", int(counts.get("REPRODUCED", 0)))
        c3.metric("Not Reproduced", int(counts.get("NOT_REPRODUCED", 0)))
        c4.metric("Compatibility Errors", int(counts.get("COMPATIBILITY_ERROR", 0)))

        fig = px.bar(
            b4q_df["reproduction_status"].value_counts().reset_index(),
            x="reproduction_status",
            y="count",
            color="reproduction_status",
            title="Bugs4Q Reproduction & Compatibility Summary",
            template="plotly_dark",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(b4q_df, use_container_width=True, hide_index=True)

    st.divider()
    sel_bug = st.selectbox("Inspect Bugs4Q Source Pair", options=meta_df["bug_id"].tolist())
    src = get_bugs4q_case_source(sel_bug)
    st.write(f"**Issue:** `{src['issue_id']}` | **Original Qiskit:** `{src['original_qiskit_version']}` | **Type:** `{src['defect_type']}`")
    st.caption(src["description"])
    col_b, col_f = st.columns(2)
    with col_b:
        st.subheader("Buggy Code")
        st.code(src["buggy_code"], language="python")
    with col_f:
        st.subheader("Fixed Code")
        st.code(src["fixed_code"], language="python")

with tab_stu:
    programs = list_student_programs()
    prog_ids = [p.program_id for p in programs]
    sel_pid = st.selectbox("Select Student Program", options=prog_ids)
    prog = next(p for p in programs if p.program_id == sel_pid)
    sel_inp = st.selectbox("Valid Input Specification", options=prog.valid_inputs)

    st.write(f"**{prog.name}** — {prog.description}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Qubits", prog.num_qubits)
    c2.metric("Classical Bits", prog.num_clbits)
    c3.metric("Input Qubits", str(prog.input_qubits))
    c4.metric("Output Qubits", str(prog.output_qubits))

    qc = prog.build(sel_inp)
    exp_dist = prog.get_expected_distribution(sel_inp)
    st.code(str(qc.draw(output="text")), language="text")

    if st.button("Simulate Selected Student Program (Ideal Aer)"):
        sim = run_simulation(qc, shots=1000, noise_model="ideal", seed=42)
        oracle = QuantumTestOracle(alpha=0.05, seed=42)
        ores = oracle.evaluate_against_expected(sim.counts, exp_dist, seed=42)
        st.success(ores.explanation) if ores.passed else st.error(ores.explanation)
        df_cmp = pd.DataFrame(
            [
                {
                    "Bitstring": k,
                    "Expected Prob": round(exp_dist[k], 4),
                    "Observed Prob": round(sim.probabilities.get(k, 0.0), 4),
                    "Counts": sim.counts.get(k, 0),
                }
                for k in sorted(exp_dist.keys())
            ]
        )
        st.dataframe(df_cmp, use_container_width=True, hide_index=True)
