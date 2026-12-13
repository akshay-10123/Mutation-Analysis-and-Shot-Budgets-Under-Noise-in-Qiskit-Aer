"""Bugs4Q real-bug reproduction and compatibility verification engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from benchmarks.compatibility_checker import inspect_script_compatibility
from config_loader import get_logger, resolve_path
from reproducibility.environment_manager import HistoricalEnvManager

logger = get_logger(__name__)


@dataclass
class BugVerificationResult:
    """Empirical reproduction outcome for a single Bugs4Q buggy/fixed pair."""

    bug_id: str
    issue_id: str
    original_qiskit_version: str
    environment_used: str
    compatibility_status: str  # COMPATIBLE | COMPATIBILITY_ERROR | ENV_NOT_PROVISIONED
    reproduction_status: str   # REPRODUCED | NOT_REPRODUCED | COMPATIBILITY_ERROR
    buggy_returncode: int
    fixed_returncode: int
    buggy_defect_observed: str
    fixed_behavior_observed: str
    detected_legacy_apis: str
    notes: str

    def to_dict(self) -> dict[str, Any]:
        """Convert verification outcome to dictionary."""
        return asdict(self)


def _extract_error_line(stderr: str) -> str:
    """Extract the most informative error line from a Python traceback."""
    lines = [ln.strip() for ln in stderr.strip().splitlines() if ln.strip()]
    return lines[-1][:240] if lines else ""


def _classify_compatibility_failure(stderr: str) -> bool:
    """Determine whether a failure stems from removed APIs/missing historical dependencies."""
    markers = (
        "ImportError",
        "ModuleNotFoundError",
        "NameError",
        "has no attribute 'c_if'",
        "has no attribute 'bind_parameters'",
        "has no attribute 'iden'",
        "has no attribute 'u1'",
        "has no attribute 'cu1'",
        "has no attribute 'cnot'",
    )
    return any(m in stderr for m in markers)


def verify_bugs4q_case(
    row: dict[str, Any],
    env_name: str = "modern",
    timeout_s: int = 25,
) -> BugVerificationResult:
    """Execute the verbatim buggy and fixed scripts of a Bugs4Q case in target env."""
    bug_id = str(row["bug_id"])
    issue_id = str(row["issue_id"])
    orig_ver = str(row["original_qiskit_version"])
    buggy_path = resolve_path(row["buggy_path"])
    fixed_path = resolve_path(row["fixed_path"])

    compat = inspect_script_compatibility(buggy_path)
    mgr = HistoricalEnvManager()

    if env_name != "modern" and mgr.get_python_executable(env_name) is None:
        return BugVerificationResult(
            bug_id=bug_id,
            issue_id=issue_id,
            original_qiskit_version=orig_ver,
            environment_used=env_name,
            compatibility_status="ENV_NOT_PROVISIONED",
            reproduction_status="COMPATIBILITY_ERROR",
            buggy_returncode=-1,
            fixed_returncode=-1,
            buggy_defect_observed="Historical environment not provisioned.",
            fixed_behavior_observed="Historical environment not provisioned.",
            detected_legacy_apis=", ".join(compat.detected_legacy_apis),
            notes=compat.notes,
        )

    bug_run = mgr.run_script_in_env(env_name, buggy_path, timeout_s=timeout_s)
    fix_run = mgr.run_script_in_env(env_name, fixed_path, timeout_s=timeout_s)

    bug_rc = int(bug_run["returncode"])
    fix_rc = int(fix_run["returncode"])
    bug_err = _extract_error_line(bug_run["stderr"])
    fix_err = _extract_error_line(fix_run["stderr"])
    bug_out = bug_run["stdout"].strip()[:240]
    fix_out = fix_run["stdout"].strip()[:240]

    # Case 1: Fixed script fails with environment/API incompatibility -> cannot validate in this env
    if fix_rc != 0 and _classify_compatibility_failure(fix_run["stderr"]):
        return BugVerificationResult(
            bug_id=bug_id,
            issue_id=issue_id,
            original_qiskit_version=orig_ver,
            environment_used=env_name,
            compatibility_status="COMPATIBILITY_ERROR",
            reproduction_status="COMPATIBILITY_ERROR",
            buggy_returncode=bug_rc,
            fixed_returncode=fix_rc,
            buggy_defect_observed=bug_err or bug_out or f"Exit {bug_rc}",
            fixed_behavior_observed=fix_err or f"Exit {fix_rc}",
            detected_legacy_apis=", ".join(compat.detected_legacy_apis),
            notes=f"Fixed version incompatible with '{env_name}': {fix_err}",
        )

    # Case 2: Buggy throws an exception (crash defect) AND Fixed executes cleanly (rc == 0)
    if bug_rc != 0 and fix_rc == 0:
        # Distinguish intentional API/crash defect vs missing legacy module on buggy only
        if "ModuleNotFoundError" in bug_run["stderr"] and "qiskit" in bug_err:
            compat_stat = "COMPATIBILITY_ERROR"
            repro_stat = "COMPATIBILITY_ERROR"
            note = f"Buggy relies on removed module: {bug_err}"
        else:
            compat_stat = "COMPATIBLE"
            repro_stat = "REPRODUCED"
            note = f"Buggy raises defect ({bug_err}); fixed resolves cleanly."
        return BugVerificationResult(
            bug_id=bug_id,
            issue_id=issue_id,
            original_qiskit_version=orig_ver,
            environment_used=env_name,
            compatibility_status=compat_stat,
            reproduction_status=repro_stat,
            buggy_returncode=bug_rc,
            fixed_returncode=fix_rc,
            buggy_defect_observed=bug_err or f"Exit {bug_rc}",
            fixed_behavior_observed=fix_out or "Executed cleanly (exit 0)",
            detected_legacy_apis=", ".join(compat.detected_legacy_apis),
            notes=note,
        )

    # Case 3: Both execute (rc == 0) -> check whether observable output differs (output-wrong defect)
    if bug_rc == 0 and fix_rc == 0:
        if bug_out != fix_out:
            return BugVerificationResult(
                bug_id=bug_id,
                issue_id=issue_id,
                original_qiskit_version=orig_ver,
                environment_used=env_name,
                compatibility_status="COMPATIBLE",
                reproduction_status="REPRODUCED",
                buggy_returncode=bug_rc,
                fixed_returncode=fix_rc,
                buggy_defect_observed=f"Output: {bug_out}",
                fixed_behavior_observed=f"Output: {fix_out}",
                detected_legacy_apis=", ".join(compat.detected_legacy_apis),
                notes="Buggy and fixed produce demonstrably different outputs.",
            )
        return BugVerificationResult(
            bug_id=bug_id,
            issue_id=issue_id,
            original_qiskit_version=orig_ver,
            environment_used=env_name,
            compatibility_status="COMPATIBLE",
            reproduction_status="NOT_REPRODUCED",
            buggy_returncode=bug_rc,
            fixed_returncode=fix_rc,
            buggy_defect_observed=bug_out or "No observable failure/output diff (exit 0)",
            fixed_behavior_observed=fix_out or "Exit 0",
            detected_legacy_apis=", ".join(compat.detected_legacy_apis),
            notes=(
                "Both scripts exited 0 with identical stdout; bug may already be fixed in "
                f"'{env_name}' or manifest only in visual/non-printed attributes."
            ),
        )

    # Case 4: Both failed with non-import errors or fixed failed
    return BugVerificationResult(
        bug_id=bug_id,
        issue_id=issue_id,
        original_qiskit_version=orig_ver,
        environment_used=env_name,
        compatibility_status="COMPATIBILITY_ERROR",
        reproduction_status="COMPATIBILITY_ERROR",
        buggy_returncode=bug_rc,
        fixed_returncode=fix_rc,
        buggy_defect_observed=bug_err or f"Exit {bug_rc}",
        fixed_behavior_observed=fix_err or f"Exit {fix_rc}",
        detected_legacy_apis=", ".join(compat.detected_legacy_apis),
        notes=f"Fixed script did not pass in '{env_name}': {fix_err}",
    )


def run_all_bugs4q_verifications(
    metadata_df: pd.DataFrame,
    prefer_recommended_env: bool = True,
) -> pd.DataFrame:
    """Verify all Bugs4Q cases in modern and (when provisioned) recommended historical env."""
    mgr = HistoricalEnvManager()
    records: list[dict[str, Any]] = []

    for _, row in metadata_df.iterrows():
        row_dict = row.to_dict()
        rec_env = str(row_dict.get("recommended_env", "modern"))
        target_env = "modern"
        if prefer_recommended_env and rec_env != "modern":
            if mgr.get_python_executable(rec_env) is not None:
                target_env = rec_env

        res = verify_bugs4q_case(row_dict, env_name=target_env)
        # If modern failed with compatibility error and recommended historical env exists, retry there
        if (
            res.compatibility_status == "COMPATIBILITY_ERROR"
            and target_env == "modern"
            and rec_env != "modern"
            and mgr.get_python_executable(rec_env) is not None
        ):
            res = verify_bugs4q_case(row_dict, env_name=rec_env)

        records.append(res.to_dict())

    return pd.DataFrame(records)
