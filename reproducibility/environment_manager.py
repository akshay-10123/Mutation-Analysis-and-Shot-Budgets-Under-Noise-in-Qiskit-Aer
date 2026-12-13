"""Environment capture and isolated historical environment execution manager."""

from __future__ import annotations

import importlib
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from config_loader import get_logger, resolve_path

logger = get_logger(__name__)

TRACKED_PACKAGES = (
    "qiskit",
    "qiskit_aer",
    "scipy",
    "numpy",
    "pandas",
    "scikit-learn",
    "matplotlib",
    "plotly",
    "streamlit",
    "pytest",
    "PyYAML",
)


def _package_version(pkg_import_or_dist: str) -> str:
    """Resolve installed version via importlib.metadata or module.__version__."""
    import importlib.metadata as md

    candidates = [pkg_import_or_dist, pkg_import_or_dist.replace("_", "-")]
    for cand in candidates:
        try:
            return md.version(cand)
        except md.PackageNotFoundError:
            pass
    try:
        mod = importlib.import_module(pkg_import_or_dist.replace("-", "_"))
        return str(getattr(mod, "__version__", "installed"))
    except ImportError:
        return "not_installed"


def capture_environment_info() -> dict[str, Any]:
    """Capture full runtime environment versions, OS, and hardware metadata."""
    packages = {pkg: _package_version(pkg) for pkg in TRACKED_PACKAGES}
    return {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "python_executable": sys.executable,
        "os": platform.system(),
        "os_release": platform.release(),
        "os_platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "packages": packages,
    }


def load_version_registry() -> dict[str, Any]:
    """Load reproducibility/version_registry.yaml."""
    reg_path = resolve_path("reproducibility/version_registry.yaml")
    with reg_path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


class HistoricalEnvManager:
    """Manages isolated Python virtual environments for historical Bugs4Q reproduction."""

    def __init__(self, envs_root: str | Path = "reproducibility/envs") -> None:
        self.envs_root = resolve_path(envs_root)
        self.envs_root.mkdir(parents=True, exist_ok=True)

    def get_python_executable(self, env_name: str) -> Path | None:
        """Return path to python executable inside an isolated env if present."""
        if env_name in ("modern", "primary", "default"):
            return Path(sys.executable)
        env_dir = self.envs_root / env_name
        win_py = env_dir / "Scripts" / "python.exe"
        nix_py = env_dir / "bin" / "python"
        if win_py.exists():
            return win_py
        if nix_py.exists():
            return nix_py
        return None

    def ensure_historical_env(
        self,
        env_name: str,
        packages: list[str],
        timeout_s: int = 300,
    ) -> tuple[bool, str, Path | None]:
        """Create an isolated venv and install historical packages if not already present."""
        existing = self.get_python_executable(env_name)
        if existing is not None:
            return (True, f"Using existing isolated environment '{env_name}'.", existing)

        env_dir = self.envs_root / env_name
        try:
            logger.info("Creating isolated historical environment %s at %s", env_name, env_dir)
            subprocess.run(
                [sys.executable, "-m", "venv", str(env_dir)],
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
            py_exe = self.get_python_executable(env_name)
            if py_exe is None:
                return (False, f"Created venv {env_dir} but python executable not found.", None)

            cmd = [str(py_exe), "-m", "pip", "install", "--quiet", *packages]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            if proc.returncode != 0:
                return (
                    False,
                    f"Package installation failed in '{env_name}': {proc.stderr.strip()[:500]}",
                    None,
                )
            return (True, f"Provisioned isolated environment '{env_name}'.", py_exe)
        except Exception as exc:
            return (False, f"Environment setup error for '{env_name}': {exc}", None)

    def run_script_in_env(
        self,
        env_name: str,
        script_path: str | Path,
        timeout_s: int = 30,
    ) -> dict[str, Any]:
        """Execute a Python script inside the specified environment and capture output."""
        py_exe = self.get_python_executable(env_name)
        if py_exe is None:
            return {
                "executed": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"Isolated environment '{env_name}' is not provisioned.",
                "python_executable": "",
            }

        target = resolve_path(script_path)
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.run(
                [str(py_exe), str(target)],
                capture_output=True,
                text=True,
                timeout=timeout_s,
                env=env,
            )
            return {
                "executed": True,
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "python_executable": str(py_exe),
            }
        except subprocess.TimeoutExpired:
            return {
                "executed": False,
                "returncode": -2,
                "stdout": "",
                "stderr": f"Execution timed out after {timeout_s}s.",
                "python_executable": str(py_exe),
            }
        except Exception as exc:
            return {
                "executed": False,
                "returncode": -3,
                "stdout": "",
                "stderr": str(exc),
                "python_executable": str(py_exe),
            }
