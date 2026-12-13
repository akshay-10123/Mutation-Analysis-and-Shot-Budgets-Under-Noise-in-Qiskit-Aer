"""Experiment manifest creation and persistence for full reproducibility."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config_loader import resolve_path
from reproducibility.environment_manager import capture_environment_info


@dataclass
class ExperimentManifest:
    """Structured provenance record for an executed experiment."""

    manifest_id: str
    experiment_type: str
    created_at_utc: str
    random_seed: int
    bug_id: str | None
    parameters: dict[str, Any]
    environment: dict[str, Any]
    execution_settings: dict[str, Any] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert manifest to JSON-serializable dictionary."""
        return asdict(self)

    def save(self, output_dir: str | Path = "results/manifests") -> Path:
        """Persist manifest JSON file to disk."""
        target_dir = resolve_path(output_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        out_path = target_dir / f"{self.manifest_id}.json"
        out_path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return out_path


def create_manifest(
    experiment_type: str,
    random_seed: int,
    parameters: dict[str, Any],
    bug_id: str | None = None,
    execution_settings: dict[str, Any] | None = None,
    artifacts: list[str] | None = None,
    notes: str = "",
) -> ExperimentManifest:
    """Build an ExperimentManifest populated with current runtime environment info."""
    ts = datetime.now(timezone.utc)
    mid = f"MAN_{experiment_type}_{ts.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    return ExperimentManifest(
        manifest_id=mid,
        experiment_type=experiment_type,
        created_at_utc=ts.isoformat(),
        random_seed=int(random_seed),
        bug_id=bug_id,
        parameters=parameters,
        environment=capture_environment_info(),
        execution_settings=execution_settings or {},
        artifacts=artifacts or [],
        notes=notes,
    )
