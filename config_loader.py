"""Configuration and logging utilities for the Quantum Testing Framework."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent


def get_project_root() -> Path:
    """Return the absolute path to the project root directory."""
    return PROJECT_ROOT


def resolve_path(path_value: str | Path) -> Path:
    """Resolve a path relative to the project root unless already absolute."""
    path = Path(path_value)
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def load_config(config_path: Optional[str | Path] = None) -> dict[str, Any]:
    """Load configuration parameters from config.yaml."""
    target = Path(config_path) if config_path is not None else PROJECT_ROOT / "config.yaml"
    if not target.exists():
        raise FileNotFoundError(f"Configuration file not found: {target}")
    with target.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid configuration structure in {target}")
    return data


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """Create or retrieve a formatted module logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
