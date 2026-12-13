"""Unified loader for Bugs4Q real-bug benchmarks and 10 student quantum programs."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from benchmarks.student_programs.programs import (
    STUDENT_PROGRAMS,
    StudentProgramSpec,
    get_student_program,
    list_student_programs,
)
from config_loader import resolve_path


def load_bugs4q_metadata(
    csv_path: str | Path = "benchmarks/benchmark_metadata.csv",
) -> pd.DataFrame:
    """Load metadata for the 20 curated Bugs4Q benchmark pairs."""
    target = resolve_path(csv_path)
    if not target.exists():
        raise FileNotFoundError(f"Benchmark metadata CSV not found: {target}")
    return pd.read_csv(target)


def get_bugs4q_case_source(bug_id: str) -> dict[str, str]:
    """Return buggy and fixed source code and metadata for a Bugs4Q bug ID."""
    df = load_bugs4q_metadata()
    matches = df[df["bug_id"] == bug_id]
    if matches.empty:
        raise ValueError(f"Unknown Bugs4Q bug_id '{bug_id}'.")
    row = matches.iloc[0]
    bug_code = resolve_path(row["buggy_path"]).read_text(encoding="utf-8", errors="replace")
    fix_code = resolve_path(row["fixed_path"]).read_text(encoding="utf-8", errors="replace")
    return {
        "bug_id": str(row["bug_id"]),
        "issue_id": str(row["issue_id"]),
        "original_qiskit_version": str(row["original_qiskit_version"]),
        "recommended_env": str(row["recommended_env"]),
        "defect_type": str(row["defect_type"]),
        "description": str(row["description"]),
        "buggy_code": bug_code,
        "fixed_code": fix_code,
    }


__all__ = [
    "STUDENT_PROGRAMS",
    "StudentProgramSpec",
    "get_bugs4q_case_source",
    "get_student_program",
    "list_student_programs",
    "load_bugs4q_metadata",
]
