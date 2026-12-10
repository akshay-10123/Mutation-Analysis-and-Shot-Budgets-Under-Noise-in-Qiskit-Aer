"""Page 6: Experiment History, Comparison, CSV/Markdown Reports & Figures."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analysis.report_generator import generate_markdown_report
from config_loader import load_config, resolve_path
from dashboard.components.charts import apply_research_theme
from database.db_manager import DatabaseManager

st.set_page_config(page_title="Reports & History", page_icon="📊", layout="wide")
apply_research_theme()
cfg = load_config()
db = DatabaseManager()

st.title("📊 Experiment Reports & History")
st.caption("Browse SQLite experiment history, compare runs, generate research summaries, and download figures.")

exp_type = st.selectbox(
    "Filter by Experiment Type",
    options=["All", "mutation", "shot_analysis", "noise_analysis"],
)
circuit_filter = st.selectbox(
    "Filter by Circuit",
    options=["All", "bell_state", "ghz_state", "quantum_teleportation"],
)

df = db.list_experiments(
    experiment_type=None if exp_type == "All" else exp_type,
    circuit_name=None if circuit_filter == "All" else circuit_filter,
    limit=500,
)

if df.empty:
    st.info("No stored experiments match the selected filters yet.")
else:
    st.subheader("Stored Experiments")
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.download_button(
        "Download Full Experiment History CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="experiment_history.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("Compare Selected Experiments")
    selected_ids = st.multiselect(
        "Choose Experiment IDs to Compare",
        options=df["experiment_id"].tolist()[:100],
    )
    if selected_ids:
        cmp_df = db.compare_experiments(selected_ids)
        st.dataframe(cmp_df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("Generated CSV Reports & Research Summary")
mut_csv = resolve_path(cfg["storage"]["mutation_csv"])
shot_csv = resolve_path(cfg["storage"]["shot_csv"])
noise_csv = resolve_path(cfg["storage"]["noise_csv"])

mut_df = pd.read_csv(mut_csv) if mut_csv.exists() and mut_csv.stat().st_size > 0 else pd.DataFrame()
shot_df = pd.read_csv(shot_csv) if shot_csv.exists() and shot_csv.stat().st_size > 0 else pd.DataFrame()
noise_df = pd.read_csv(noise_csv) if noise_csv.exists() and noise_csv.stat().st_size > 0 else pd.DataFrame()

if st.button("Generate Research Summary Markdown"):
    md_text = generate_markdown_report(mutation_df=mut_df, shot_df=shot_df, noise_df=noise_df)
    st.markdown(md_text)
    st.download_button(
        "Download Research Report (.md)",
        data=md_text.encode("utf-8"),
        file_name="quantum_testing_report.md",
        mime="text/markdown",
    )

st.divider()
st.subheader("Saved Experiment Figures")
fig_dir = resolve_path(cfg["storage"]["figures_dir"])
png_files = sorted(fig_dir.glob("*.png")) if fig_dir.exists() else []
if not png_files:
    st.info("No PNG figures saved in `results/figures/` yet. Run the experiment scripts to generate them.")
else:
    cols = st.columns(2)
    for idx, img_path in enumerate(png_files):
        with cols[idx % 2]:
            st.image(str(img_path), caption=img_path.name, use_container_width=True)
            st.download_button(
                f"Download {img_path.name}",
                data=img_path.read_bytes(),
                file_name=img_path.name,
                mime="image/png",
                key=f"dl_{img_path.name}",
            )
