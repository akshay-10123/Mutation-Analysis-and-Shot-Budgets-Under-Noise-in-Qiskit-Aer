"""Overview Dashboard for the Quantum Mutation & Noise Testing Framework."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config_loader import load_config
from dashboard.components.charts import apply_research_theme
from database.db_manager import DatabaseManager

st.set_page_config(
    page_title="Quantum Testing Research Platform",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_research_theme()
cfg = load_config()
db = DatabaseManager()

st.markdown(
    """
    <div class="qtf-banner">
      <h2 style="margin:0;">⚛️ Testing Quantum Programs: Mutation Analysis & Shot Budgets Under Noise</h2>
      <p style="margin:0.4rem 0 0 0; opacity:0.85;">
        Qiskit Aer experimental workbench for quantum mutation testing, finite-shot statistical power,
        and realistic quantum hardware noise sensitivity.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Platform Configuration")
    mode = st.radio(
        "Execution Mode",
        options=["quick", "full"],
        index=0 if cfg.get("project", {}).get("mode", "quick") == "quick" else 1,
        help="Quick mode uses smaller shot budgets and trial counts for interactive CPU runs.",
    )
    st.session_state["execution_mode"] = mode
    st.info(
        f"Default Circuit: `{cfg['circuits']['default_circuit']}`\n\n"
        f"Default Alpha: `{cfg['test_oracle']['significance_level']}`\n\n"
        f"Default Seed: `{cfg['project']['random_seed']}`"
    )

stats = db.get_overview_stats()
history_df = db.list_experiments(limit=200)

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Total Records", stats["total_experiments"])
c2.metric("Circuits Tested", stats["circuits_tested"])
c3.metric("Mutants Evaluated", stats["total_mutants"])
c4.metric("Avg Mutation Score", f"{stats['mean_mutation_score']:.1f}%")
c5.metric("Avg Detection Acc.", f"{stats['mean_detection_accuracy']:.1%}")
c6.metric("Simulation Mode", mode.upper())

st.divider()
st.subheader("Recent Experimental Records (SQLite History)")
if history_df.empty:
    st.warning(
        "No stored experiments found in SQLite yet. Run an experiment from the pages on the left "
        "(Mutation Testing, Shot Analysis, or Noise Analysis) or execute the CLI scripts in `experiments/`."
    )
else:
    display_cols = [
        c
        for c in (
            "experiment_id",
            "created_at",
            "experiment_type",
            "circuit_name",
            "mutation_type",
            "shot_count",
            "noise_model",
            "noise_probability",
            "mutation_classification",
            "mutation_score",
            "detection_accuracy",
            "execution_time",
        )
        if c in history_df.columns
    ]
    st.dataframe(history_df[display_cols].head(50), use_container_width=True)
