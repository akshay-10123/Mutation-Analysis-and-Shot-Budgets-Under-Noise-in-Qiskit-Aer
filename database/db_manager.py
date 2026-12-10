"""SQLite experiment persistence, deduplication, comparison, and CSV export."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import pandas as pd

from config_loader import load_config, resolve_path


class DuplicateExperimentError(ValueError):
    """Raised when attempting to insert a duplicate experiment_id."""


class DatabaseManager:
    """Manages SQLite storage for quantum mutation, shot, and noise experiments."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        cfg_path = load_config().get("storage", {}).get("database_path", "results/experiments.db")
        self.db_path = resolve_path(db_path if db_path is not None else cfg_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    experiment_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    experiment_type TEXT NOT NULL,
                    circuit_name TEXT NOT NULL,
                    mutation_type TEXT NOT NULL,
                    mutant_id TEXT NOT NULL,
                    shot_count INTEGER NOT NULL,
                    noise_model TEXT NOT NULL,
                    noise_probability REAL NOT NULL,
                    random_seed INTEGER NOT NULL,
                    test_outcome TEXT NOT NULL,
                    mutation_classification TEXT NOT NULL,
                    mutation_score REAL NOT NULL,
                    detection_accuracy REAL NOT NULL,
                    execution_time REAL NOT NULL,
                    statistical_results TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def generate_experiment_id(prefix: str = "EXP") -> str:
        """Generate a unique experiment identifier."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        short_uid = uuid.uuid4().hex[:8]
        return f"{prefix}_{ts}_{short_uid}"

    def save_experiment(
        self,
        record: dict[str, Any],
        on_duplicate: str = "raise",
    ) -> str:
        """Persist a single experiment record to SQLite.

        Args:
            record: Experiment dictionary containing required metadata and metrics.
            on_duplicate: 'raise' raises DuplicateExperimentError on existing experiment_id;
                          'skip' ignores duplicate and returns existing experiment_id.
        """
        exp_id = str(record.get("experiment_id") or self.generate_experiment_id())
        created_at = str(
            record.get("created_at") or datetime.now(timezone.utc).isoformat()
        )
        stat_raw = record.get("statistical_results", {})
        stat_json = stat_raw if isinstance(stat_raw, str) else json.dumps(stat_raw)

        payload = (
            exp_id,
            created_at,
            str(record.get("experiment_type", "mutation")),
            str(record.get("circuit_name", "")),
            str(record.get("mutation_type", "")),
            str(record.get("mutant_id", "")),
            int(record.get("shot_count", 0)),
            str(record.get("noise_model", "ideal")),
            float(record.get("noise_probability", 0.0)),
            int(record.get("random_seed", 42)),
            str(record.get("test_outcome", "")),
            str(record.get("mutation_classification", "")),
            float(record.get("mutation_score", 0.0)),
            float(record.get("detection_accuracy", 0.0)),
            float(record.get("execution_time", 0.0)),
            stat_json,
        )

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM experiments WHERE experiment_id = ?",
                (exp_id,),
            ).fetchone()
            if existing is not None:
                if on_duplicate == "skip":
                    return exp_id
                raise DuplicateExperimentError(
                    f"Experiment ID '{exp_id}' already exists in database."
                )

            conn.execute(
                """
                INSERT INTO experiments (
                    experiment_id, created_at, experiment_type, circuit_name,
                    mutation_type, mutant_id, shot_count, noise_model,
                    noise_probability, random_seed, test_outcome,
                    mutation_classification, mutation_score, detection_accuracy,
                    execution_time, statistical_results
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )
            conn.commit()
        return exp_id

    def save_experiments_batch(
        self,
        records: Sequence[dict[str, Any]],
        on_duplicate: str = "skip",
    ) -> list[str]:
        """Persist a batch of experiment records, skipping or raising on duplicates."""
        saved_ids: list[str] = []
        for rec in records:
            saved_ids.append(self.save_experiment(rec, on_duplicate=on_duplicate))
        return saved_ids

    def get_experiment(self, experiment_id: str) -> dict[str, Any] | None:
        """Retrieve a single experiment record by ID, parsing statistical_results JSON."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM experiments WHERE experiment_id = ?",
                (experiment_id,),
            ).fetchone()
        if row is None:
            return None
        data = dict(row)
        try:
            data["statistical_results"] = json.loads(data["statistical_results"])
        except Exception:
            pass
        return data

    def list_experiments(
        self,
        experiment_type: str | None = None,
        circuit_name: str | None = None,
        limit: int = 500,
    ) -> pd.DataFrame:
        """Return experiment history as a pandas DataFrame ordered newest first."""
        clauses: list[str] = []
        params: list[Any] = []
        if experiment_type:
            clauses.append("experiment_type = ?")
            params.append(experiment_type)
        if circuit_name:
            clauses.append("circuit_name = ?")
            params.append(circuit_name)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM experiments {where_sql} ORDER BY created_at DESC LIMIT ?"
        params.append(int(limit))

        with self._connect() as conn:
            df = pd.read_sql_query(sql, conn, params=params)
        return df

    def compare_experiments(self, experiment_ids: Sequence[str]) -> pd.DataFrame:
        """Return a side-by-side DataFrame comparing selected experiment IDs."""
        if not experiment_ids:
            return pd.DataFrame()
        placeholders = ",".join("?" for _ in experiment_ids)
        sql = f"SELECT * FROM experiments WHERE experiment_id IN ({placeholders}) ORDER BY created_at DESC"
        with self._connect() as conn:
            return pd.read_sql_query(sql, conn, params=list(experiment_ids))

    def export_history_csv(self, output_path: str | Path) -> Path:
        """Export all stored experiments to a CSV file."""
        df = self.list_experiments(limit=100000)
        target = resolve_path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(target, index=False)
        return target

    def get_overview_stats(self) -> dict[str, Any]:
        """Compute aggregate summary counters across stored experiment records."""
        df = self.list_experiments(limit=100000)
        if df.empty:
            return {
                "total_experiments": 0,
                "circuits_tested": 0,
                "total_mutants": 0,
                "mean_mutation_score": 0.0,
                "mean_detection_accuracy": 0.0,
            }
        mut_rows = df[df["experiment_type"] == "mutation"]
        shot_rows = df[df["detection_accuracy"] > 0]
        return {
            "total_experiments": int(len(df)),
            "circuits_tested": int(df["circuit_name"].nunique()),
            "total_mutants": int(mut_rows["mutant_id"].replace("", pd.NA).dropna().nunique()),
            "mean_mutation_score": float(mut_rows["mutation_score"].mean()) if not mut_rows.empty else 0.0,
            "mean_detection_accuracy": float(shot_rows["detection_accuracy"].mean()) if not shot_rows.empty else 0.0,
        }
