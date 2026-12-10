"""Page 5: Quantum Noise Sensitivity & Ideal vs. Noisy Comparison."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.metrics import compute_classification_metrics, mutation_score as calc_mutation_score
from circuits.circuit_loader import SUPPORTED_CIRCUITS, load_circuit
from config_loader import load_config
from dashboard.components.charts import apply_research_theme
from database.db_manager import DatabaseManager
from mutation_testing.mutant_generator import MutantGenerator
from mutation_testing.mutation_analyzer import analyze_mutants, verify_behavioral_equivalence
from simulation.noise_models import SUPPORTED_NOISE_MODELS, get_noise_model_info
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle
from visualization.noise_plots import (
    plotly_accuracy_vs_shots_by_noise,
    plotly_ideal_vs_noisy_distribution,
    plotly_noise_model_comparison,
    plotly_noise_probability_vs_mutation_score,
)

st.set_page_config(page_title="Noise Analysis", page_icon="📡", layout="wide")
apply_research_theme()
cfg = load_config()
db = DatabaseManager()

st.title("📡 Noise Analysis Under Qiskit Aer")
st.caption("Investigate how depolarizing, amplitude damping, phase damping, and readout errors affect mutation detection.")

with st.sidebar:
    circuit_name = st.selectbox("Circuit", options=list(SUPPORTED_CIRCUITS))
    noise_models = st.multiselect(
        "Noise Models to Compare",
        options=[m for m in SUPPORTED_NOISE_MODELS if m != "ideal"],
        default=[m for m in SUPPORTED_NOISE_MODELS if m != "ideal"],
    )
    noise_probs = st.multiselect(
        "Noise Probabilities",
        options=cfg["simulation"]["noise_probabilities"],
        default=cfg["simulation"]["noise_probabilities"],
    )
    shot_budgets = st.multiselect(
        "Shot Budgets",
        options=cfg["simulation"]["available_shot_budgets"],
        default=[500, 1000, 2000],
    )
    num_mutants = st.slider("Mutants per Circuit", min_value=4, max_value=24, value=8)
    seed = st.number_input("Seed", min_value=0, value=int(cfg["project"]["random_seed"]), step=1)
    save_to_db = st.checkbox("Save Noise Results to SQLite", value=True)

if st.button("Run Noise Sensitivity Experiment", type="primary"):
    if not noise_models or not noise_probs or not shot_budgets:
        st.error("Select at least one noise model, probability, and shot budget.")
    else:
        orig_qc = load_circuit(circuit_name)
        generator = MutantGenerator(seed=int(seed))
        mutants = generator.generate_mutants(orig_qc, num_mutants=int(num_mutants), seed=int(seed))
        valid_mutants = [m for m in mutants if m.record.is_valid]
        truth_eq = {
            m.mutant_id: verify_behavioral_equivalence(orig_qc, m.circuit, seed=int(seed) + i)[0]
            for i, m in enumerate(valid_mutants)
        }
        oracle = QuantumTestOracle(alpha=cfg["test_oracle"]["significance_level"], seed=int(seed))

        rows = []
        total_steps = len(noise_models) * len(noise_probs) * len(shot_budgets)
        prog = st.progress(0.0)
        step = 0

        for nm in noise_models:
            for prob in sorted(noise_probs):
                for shots in sorted(shot_budgets):
                    evals, summary = analyze_mutants(
                        original_circuit=orig_qc,
                        mutants=valid_mutants,
                        shots=int(shots),
                        noise_model=nm,
                        noise_probability=float(prob),
                        seed=int(seed),
                        check_equivalence=False,
                    )
                    tp = tn = fp = fn = 0
                    for ev in evals:
                        is_faulty = not truth_eq[ev.mutant_id]
                        pred_faulty = ev.classification == "KILLED"
                        if is_faulty and pred_faulty:
                            tp += 1
                        elif is_faulty and not pred_faulty:
                            fn += 1
                        elif not is_faulty and pred_faulty:
                            fp += 1
                        else:
                            tn += 1

                    # Control run for FPR measurement
                    orig_a = run_simulation(orig_qc, shots=int(shots), noise_model=nm, noise_probability=float(prob), seed=int(seed))
                    orig_b = run_simulation(orig_qc, shots=int(shots), noise_model=nm, noise_probability=float(prob), seed=int(seed) + 9999)
                    ctrl_res = oracle.compare_executions(orig_a.counts, orig_b.counts, seed=int(seed) + 9999)
                    if ctrl_res.passed:
                        tn += 1
                    else:
                        fp += 1

                    cm = compute_classification_metrics(tp=tp, tn=tn, fp=fp, fn=fn)
                    mean_tvd = sum(e.tvd for e in evals) / len(evals) if evals else 0.0
                    equiv_count = sum(1 for v in truth_eq.values() if v)
                    adj_mut_score = calc_mutation_score(
                        killed=tp,
                        valid=len(valid_mutants),
                        confirmed_equivalent=equiv_count,
                    )
                    row = {
                        "circuit_name": circuit_name,
                        "noise_model": nm,
                        "noise_probability": float(prob),
                        "shots": int(shots),
                        "killed_mutants": tp,
                        "survived_mutants": fn,
                        "equivalent_mutants": equiv_count,
                        "mutation_score": adj_mut_score,
                        "detection_accuracy": cm.accuracy,
                        "false_positive_rate": cm.false_positive_rate,
                        "false_negative_rate": cm.false_negative_rate,
                        "mean_tvd": mean_tvd,
                    }
                    rows.append(row)

                    if save_to_db:
                        db.save_experiment(
                            {
                                "experiment_id": f"NOISE_{circuit_name}_{nm}_{prob}_{shots}_{seed}_v2",
                                "experiment_type": "noise_analysis",
                                "circuit_name": circuit_name,
                                "mutation_type": "mixed",
                                "mutant_id": f"SET_{len(valid_mutants)}",
                                "shot_count": int(shots),
                                "noise_model": nm,
                                "noise_probability": float(prob),
                                "random_seed": int(seed),
                                "test_outcome": "COMPLETED",
                                "mutation_classification": "AGGREGATE",
                                "mutation_score": adj_mut_score,
                                "detection_accuracy": cm.accuracy,
                                "execution_time": sum(e.execution_time_s for e in evals),
                                "statistical_results": row,
                            },
                            on_duplicate="skip",
                        )

                    step += 1
                    prog.progress(step / total_steps)

        noise_df = pd.DataFrame(rows)
        st.session_state["last_noise_df"] = noise_df
        ideal_res = run_simulation(orig_qc, shots=max(shot_budgets), noise_model="ideal", seed=int(seed))
        noisy_res = run_simulation(
            orig_qc,
            shots=max(shot_budgets),
            noise_model=noise_models[0],
            noise_probability=float(max(noise_probs)),
            seed=int(seed),
        )
        st.session_state["last_noise_dist_pair"] = (
            ideal_res.probabilities,
            noisy_res.probabilities,
            f"{circuit_name}: Ideal vs. {noise_models[0]} (p={max(noise_probs)})",
        )

noise_df = st.session_state.get("last_noise_df")
if noise_df is not None and not noise_df.empty:
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(plotly_noise_probability_vs_mutation_score(noise_df), use_container_width=True)
    with c2:
        st.plotly_chart(plotly_noise_model_comparison(noise_df), use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(plotly_accuracy_vs_shots_by_noise(noise_df), use_container_width=True)
    with c4:
        pair = st.session_state.get("last_noise_dist_pair")
        if pair is not None:
            st.plotly_chart(
                plotly_ideal_vs_noisy_distribution(pair[0], pair[1], title=pair[2]),
                use_container_width=True,
            )

    st.subheader("Noise Experiment Results")
    st.dataframe(noise_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Noise Analysis CSV",
        data=noise_df.to_csv(index=False).encode("utf-8"),
        file_name=f"noise_analysis_{circuit_name}.csv",
        mime="text/csv",
    )

st.divider()
st.subheader("Physical Noise Model Reference")
for m in [x for x in SUPPORTED_NOISE_MODELS if x != "ideal"]:
    info = get_noise_model_info(m)
    with st.expander(info["display_name"]):
        st.write(f"**Parameter:** {info['parameter_meaning']}")
        st.write(f"**Physical Mechanism:** {info['physical_interpretation']}")
