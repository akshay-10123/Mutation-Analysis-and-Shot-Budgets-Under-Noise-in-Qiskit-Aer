"""Deterministic random seed derivation and state management."""

from __future__ import annotations

import hashlib
import os
import random
from typing import Any

import numpy as np


def derive_seed(base_seed: int, *tags: Any) -> int:
    """Derive a reproducible 31-bit integer seed from a base seed and arbitrary tags."""
    payload = "|".join([str(int(base_seed)), *(str(t) for t in tags)])
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % (2**31 - 1)


def set_global_seeds(seed: int) -> int:
    """Set deterministic seeds across Python stdlib, NumPy, and PYTHONHASHSEED."""
    eff_seed = int(seed)
    random.seed(eff_seed)
    np.random.seed(eff_seed)
    os.environ["PYTHONHASHSEED"] = str(eff_seed)
    return eff_seed
