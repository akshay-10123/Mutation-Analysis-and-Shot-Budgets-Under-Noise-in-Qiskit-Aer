"""Expected distribution utilities and count normalization helpers."""

from __future__ import annotations

from typing import Mapping

from circuits.circuit_loader import get_expected_distribution as _loader_expected_distribution


def all_bitstrings(num_bits: int) -> list[str]:
    """Return all binary strings of length num_bits in ascending order."""
    if num_bits < 1:
        raise ValueError(f"num_bits must be >= 1, got {num_bits}.")
    return [format(i, f"0{num_bits}b") for i in range(2**num_bits)]


def normalize_counts(
    counts: Mapping[str, int],
    num_bits: int | None = None,
) -> dict[str, float]:
    """Normalize raw Qiskit measurement counts into a complete probability distribution.

    Strips any register-separating spaces in Qiskit bitstrings and ensures all
    2^num_bits basis bitstrings appear as keys.
    """
    cleaned: dict[str, int] = {}
    inferred_bits = num_bits
    for raw_key, count in counts.items():
        bitstring = raw_key.replace(" ", "")
        if inferred_bits is None:
            inferred_bits = len(bitstring)
        cleaned[bitstring] = cleaned.get(bitstring, 0) + int(count)

    if inferred_bits is None or inferred_bits < 1:
        raise ValueError("Cannot infer bitstring width from empty counts without num_bits.")

    total = sum(cleaned.values())
    domain = all_bitstrings(inferred_bits)
    if total <= 0:
        return {b: 0.0 for b in domain}
    return {b: cleaned.get(b, 0) / float(total) for b in domain}


def align_counts(
    counts: Mapping[str, int],
    num_bits: int | None = None,
) -> dict[str, int]:
    """Align raw counts over all 2^num_bits basis states with integer counts."""
    cleaned: dict[str, int] = {}
    inferred_bits = num_bits
    for raw_key, count in counts.items():
        bitstring = raw_key.replace(" ", "")
        if inferred_bits is None:
            inferred_bits = len(bitstring)
        cleaned[bitstring] = cleaned.get(bitstring, 0) + int(count)

    if inferred_bits is None or inferred_bits < 1:
        raise ValueError("Cannot infer bitstring width from empty counts without num_bits.")

    return {b: cleaned.get(b, 0) for b in all_bitstrings(inferred_bits)}


def get_expected_distribution(circuit_name: str, **kwargs) -> dict[str, float]:
    """Return the exact theoretical distribution for a supported circuit."""
    return _loader_expected_distribution(circuit_name, **kwargs)
