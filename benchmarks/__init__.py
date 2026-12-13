"""Benchmarks package: Bugs4Q real-bug suite and 10 student quantum programs."""

from benchmarks.benchmark_loader import (
    STUDENT_PROGRAMS,
    StudentProgramSpec,
    get_bugs4q_case_source,
    get_student_program,
    list_student_programs,
    load_bugs4q_metadata,
)
from benchmarks.compatibility_checker import CompatibilityReport, inspect_script_compatibility

__all__ = [
    "CompatibilityReport",
    "STUDENT_PROGRAMS",
    "StudentProgramSpec",
    "get_bugs4q_case_source",
    "get_student_program",
    "inspect_script_compatibility",
    "list_student_programs",
    "load_bugs4q_metadata",
]
