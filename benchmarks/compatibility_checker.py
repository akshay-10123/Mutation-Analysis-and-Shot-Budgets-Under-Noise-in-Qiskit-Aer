"""Static and runtime compatibility checker for legacy vs. modern Qiskit scripts."""

from __future__ import annotations

import ast
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from config_loader import resolve_path

LEGACY_API_PATTERNS: dict[str, str] = {
    "qiskit_execute": r"\bexecute\s*\(",
    "qiskit_root_aer": r"from\s+qiskit\s+import[^\n]*\bAer\b|from\s+qiskit\.providers\.aer\b",
    "basic_aer": r"\bBasicAer\b",
    "qiskit_opflow": r"qiskit\.opflow",
    "c_if": r"\.c_if\s*\(",
    "bind_parameters": r"\.bind_parameters\s*\(",
    "assemble": r"\bassemble\s*\(",
    "circuit_iden": r"\.iden\s*\(",
    "circuit_u1": r"\.u1\s*\(",
    "circuit_cu1": r"\.cu1\s*\(",
    "circuit_cnot": r"\.cnot\s*\(",
    "fake_provider_old": r"qiskit\.providers\.fake_provider|qiskit\.test\.mock",
    "qiskit_algorithms_old": r"from\s+qiskit\.algorithms\b",
    "qiskit_tools_old": r"qiskit\.tools\.",
    "ibmq_cloud": r"\bIBMQ\b",
}


@dataclass
class CompatibilityReport:
    """Compatibility diagnostics for a quantum Python script."""

    script_path: str
    syntax_valid: bool
    syntax_error: str
    detected_legacy_apis: list[str]
    likely_modern_compatible: bool
    recommended_env: str
    notes: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize compatibility report to dictionary."""
        return asdict(self)


def inspect_script_compatibility(script_path: str | Path) -> CompatibilityReport:
    """Analyze a Python script for syntax validity and deprecated Qiskit 0.x/1.x APIs."""
    target = resolve_path(script_path)
    source = target.read_text(encoding="utf-8", errors="replace")

    syntax_valid = True
    syntax_error = ""
    try:
        ast.parse(source)
    except SyntaxError as exc:
        syntax_valid = False
        syntax_error = f"SyntaxError at line {exc.lineno}: {exc.msg}"

    detected: list[str] = []
    for api_name, pattern in LEGACY_API_PATTERNS.items():
        if re.search(pattern, source):
            detected.append(api_name)

    modern_ok = syntax_valid and len(detected) == 0
    rec_env = "modern" if modern_ok else "qiskit_0_45"
    notes = (
        "No legacy Qiskit 0.x APIs detected statically."
        if modern_ok
        else f"Detected legacy patterns: {', '.join(detected) or syntax_error}."
    )

    return CompatibilityReport(
        script_path=str(script_path),
        syntax_valid=syntax_valid,
        syntax_error=syntax_error,
        detected_legacy_apis=detected,
        likely_modern_compatible=modern_ok,
        recommended_env=rec_env,
        notes=notes,
    )
