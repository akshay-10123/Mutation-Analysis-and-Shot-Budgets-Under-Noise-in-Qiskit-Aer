"""Page 3: Automated Quantum Mutation Testing."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from circuits.circuit_loader import SUPPORTED_CIRCUITS, get_expected_distribution, load_circuit
from config_loader import load_config
from dashboard.components.charts import apply_research_theme
from database.db_manager import DatabaseManager
from mutation_testing.mutation_engine import MutationEngine
from mutation_testing.mutation_operators import SUPPORTED_OPERATORS
from simulation.noise_models import SUPPORTED_NOISE_MODELS
from visualization.mutation_plots import (
    plotly_killed_vs_survived,
    plotly_mutation_score_by_operator,
    plotly_original_vs_mutated,
)

st.set_page_config(page_title="Mutation Testing", page_icon="🧬", layout="wide")
apply_research_theme()
cfg = load_config()
db = DatabaseManager()

st.title("🧬 Quantum Mutation Testing")
st.caption("Generate faulty quantum circuit mutants, execute via Qiskit Aer, and classify outcomes.")

with st.sidebar:
    circuit_name = st.selectbox("Target Circuit", options=list(SUPPORTED_CIRCUITS))
    circuit_kwargs = {}
    if circuit_name == "quantum_teleportation":
        default_basis = str(cfg["mutation_testing"].get("teleportation_mutation_basis", "X"))
        basis_options = ["X", "INVERSE", "Y", "Z"]
        basis_idx = basis_options.index(default_basis) if default_basis in basis_options else 0
        tele_basis = st.selectbox(
            "Teleportation Measurement Basis",
            options=basis_options,
            index=basis_idx,
            help="Phase-sensitive bases (X, Y, INVERSE) expose rotation and phase inversions.",
        )
        circuit_kwargs["measurement_basis"] = tele_basis
    selected_ops = st.multiselect(
        "Mutation Operators",
        options=list(SUPPORTED_OPERATORS),
        default=list(SUPPORTED_OPERATORS),
    )
    num_mutants = st.slider("Number of Mutants", min_value=3, max_value=40, value=12)
    shots = st.select_slider(
        "Measurement Shots",
        options=cfg["simulation"]["available_shot_budgets"],
        value=cfg["simulation"]["default_shots"],
    )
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
    alpha = st.number_input("Oracle Alpha", min_value=0.001, max_value=0.25, value=float(cfg["test_oracle"]["significance_level"]), step=0.01)
    seed = st.number_input("Random Seed", min_value=0, value=int(cfg["project"]["random_seed"]), step=1)
    check_eq = st.checkbox("Verify Equivalence for Surviving Mutants", value=True)
    save_to_db = st.checkbox("Save Results to SQLite", value=True)

if st.button("Generate Mutants & Run Mutation Testing", type="primary"):
    if not selected_ops:
        st.error("Select at least one mutation operator.")
    else:
        with st.spinner("Generating mutants and running Qiskit Aer evaluations..."):
            qc = load_circuit(circuit_name, **circuit_kwargs)
            exp_dist = get_expected_distribution(circuit_name, **circuit_kwargs)
            engine = MutationEngine(seed=int(seed))
            campaign = engine.run_campaign(
                original_circuit=qc,
                operators=selected_ops,
                num_mutants=int(num_mutants),
                shots=int(shots),
                noise_model=noise_model,
                noise_probability=float(noise_prob),
                alpha=float(alpha),
                seed=int(seed),
                check_equivalence=check_eq,
                expected_distribution=exp_dist,
            )
            st.session_state["last_mutation_campaign"] = campaign
            st.session_state["last_original_circuit"] = qc
            st.session_state["last_mutation_ops"] = list(selected_ops)

            if save_to_db:
                records = []
                for ev in campaign.evaluations:
                    records.append(
                        {
                            "experiment_id": f"MUT_{circuit_name}_{ev.mutant_id}_{shots}_{noise_model}_{noise_prob}_{seed}",
                            "experiment_type": "mutation",
                            "circuit_name": circuit_name,
                            "mutation_type": ev.operator,
                            "mutant_id": ev.mutant_id,
                            "shot_count": shots,
                            "noise_model": noise_model,
                            "noise_probability": float(noise_prob),
                            "random_seed": int(seed),
                            "test_outcome": "FAIL" if ev.classification == "KILLED" else "PASS",
                            "mutation_classification": ev.classification,
                            "mutation_score": campaign.summary.mutation_score,
                            "detection_accuracy": 0.0,
                            "execution_time": ev.execution_time_s,
                            "statistical_results": {
                                "tvd": ev.tvd,
                                "p_value": ev.p_value,
                                "test_name": ev.test_name,
                                "equivalence_method": ev.equivalence_method,
                            },
                        }
                    )
                db.save_experiments_batch(records, on_duplicate="skip")

campaign = st.session_state.get("last_mutation_campaign")
orig_qc = st.session_state.get("last_original_circuit")

if campaign is not None:
    s = campaign.summary
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Total Mutants", s.total_mutants)
    m2.metric("Valid", s.valid_mutants)
    m3.metric("Killed", s.killed_mutants)
    m4.metric("Survived", s.survived_mutants)
    m5.metric("Equivalent", s.equivalent_mutants)
    m6.metric("Mutation Score", f"{s.mutation_score:.2f}%")

    eval_df = pd.DataFrame([ev.to_dict() for ev in campaign.evaluations])
    plot_ops = st.session_state.get("last_mutation_ops")
    c_left, c_right = st.columns(2)
    with c_left:
        st.plotly_chart(
            plotly_mutation_score_by_operator(eval_df, operators=plot_ops),
            use_container_width=True,
        )
    with c_right:
        st.plotly_chart(plotly_killed_vs_survived(eval_df), use_container_width=True)

    st.subheader("Mutant Evaluation Details")
    display_cols = [
        "mutant_id",
        "operator",
        "original_gate",
        "mutated_gate",
        "qubit_indices",
        "classification",
        "tvd",
        "p_value",
        "equivalence_method",
        "execution_time_s",
    ]
    st.dataframe(eval_df[display_cols], use_container_width=True, hide_index=True)

    csv_bytes = eval_df[display_cols + ["explanation"]].to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Mutation Results CSV",
        data=csv_bytes,
        file_name=f"mutation_{campaign.circuit_name}_{campaign.shots}.csv",
        mime="text/csv",
    )

    if campaign.evaluations:
        st.divider()
        st.subheader("Inspect Individual Mutant vs. Original")
        mutant_ids = [ev.mutant_id for ev in campaign.evaluations]
        chosen_id = st.selectbox("Select Mutant ID", options=mutant_ids)
        ev_sel = next(ev for ev in campaign.evaluations if ev.mutant_id == chosen_id)
        mut_sel = next(m for m in campaign.mutants if m.mutant_id == chosen_id)

        d1, d2 = st.columns(2)
        with d1:
            st.caption("Original Circuit")
            st.code(str(orig_qc.draw(output="text")), language="text")
        with d2:
            st.caption(f"Mutated Circuit ({ev_sel.operator}: {ev_sel.original_gate} -> {ev_sel.mutated_gate})")
            st.code(str(mut_sel.circuit.draw(output="text")), language="text")

        st.plotly_chart(
            plotly_original_vs_mutated(
                ev_sel.original_probabilities,
                ev_sel.mutant_probabilities,
                title=f"{chosen_id} [{ev_sel.classification}] (TVD={ev_sel.tvd:.4f}, p={ev_sel.p_value:.4f})",
            ),
            use_container_width=True,
        )
