"""Human-readable Markdown and dict environment diagnostics report."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from config_loader import resolve_path
from reproducibility.environment_manager import (
    HistoricalEnvManager,
    capture_environment_info,
    load_version_registry,
)


def build_environment_report(output_path: str | Path | None = None) -> dict[str, Any]:
    """Generate a full environment and compatibility diagnostics summary."""
    env_info = capture_environment_info()
    registry = load_version_registry()
    hist_mgr = HistoricalEnvManager()

    hist_status: dict[str, dict[str, Any]] = {}
    for key, spec in registry.get("historical_environments", {}).items():
        py_exe = hist_mgr.get_python_executable(key)
        hist_status[key] = {
            "name": spec.get("name", key),
            "provisioned": py_exe is not None,
            "python_executable": str(py_exe) if py_exe else "not_provisioned",
            "notes": spec.get("notes", ""),
        }

    lines = [
        "# Environment & Reproducibility Report",
        f"- Captured UTC: {env_info['captured_at_utc']}",
        f"- OS: {env_info['os_platform']} ({env_info['machine']}, CPUs={env_info['cpu_count']})",
        f"- Python: {env_info['python_version']} (`{env_info['python_executable']}`)",
        "",
        "## Primary Environment Packages",
        "| Package | Version |",
        "|---|---|",
    ]
    for pkg, ver in env_info["packages"].items():
        lines.append(f"| {pkg} | {ver} |")

    lines.extend(
        [
            "",
            "## Historical & Reference Environments",
            "| Key | Provisioned | Notes |",
            "|---|---|---|",
        ]
    )
    for key, info in hist_status.items():
        lines.append(f"| {key} | {info['provisioned']} | {info['notes']} |")

    md_text = "\n".join(lines)
    if output_path is not None:
        target = resolve_path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(md_text, encoding="utf-8")

    return {
        "environment": env_info,
        "historical_environments": hist_status,
        "markdown": md_text,
    }
