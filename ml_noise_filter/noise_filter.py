"""Transparent ML-assisted noise filter that preserves suspicious bug alerts."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any, Mapping

import numpy as np
from qiskit import QuantumCircuit

from ml_noise_filter.feature_extractor import FEATURE_COLUMNS, extract_features
from ml_noise_filter.model_trainer import TrainedFilterBundle
from test_generation.test_oracle import QuantumTestOracle


@dataclass
class FilterDecision:
    """Transparent triage decision combining statistical oracle and ML probabilities."""

    oracle_flagged_anomaly: bool
    oracle_p_value: float
    ml_fault_probability: float
    ml_noise_probability: float
    ml_predicted_faulty: bool
    ml_predicted_noisy: bool
    triage_label: str  # CLEAN_PASS | CONFIRMED_FAULT | LIKELY_NOISE_REVIEW | ML_FAULT_SUSPECT
    suppressed_without_review: bool  # Always False: never silently discards suspicious anomalies
    inference_time_s: float

    def to_dict(self) -> dict[str, Any]:
        """Serialize decision to dictionary."""
        return asdict(self)


class MLNoiseFilter:
    """Combines statistical oracle evidence with dual ML fault/noise classifiers."""

    def __init__(
        self,
        bundle: TrainedFilterBundle,
        fault_threshold: float = 0.50,
        noise_threshold: float = 0.50,
    ) -> None:
        self.bundle = bundle
        self.fault_threshold = float(fault_threshold)
        self.noise_threshold = float(noise_threshold)

    def evaluate_execution(
        self,
        reference_counts: Mapping[str, int],
        candidate_counts: Mapping[str, int],
        reference_circuit: QuantumCircuit,
        candidate_circuit: QuantumCircuit,
        oracle: QuantumTestOracle | None = None,
        seed: int = 42,
    ) -> FilterDecision:
        """Score a candidate execution while preserving suspicious anomalies for review."""
        eff_oracle = oracle or QuantumTestOracle(seed=seed)
        feats = extract_features(
            reference_counts,
            candidate_counts,
            reference_circuit,
            candidate_circuit,
            oracle=eff_oracle,
            seed=seed,
        )
        X = np.array([[feats[col] for col in FEATURE_COLUMNS]], dtype=float)

        t0 = time.perf_counter()
        p_fault = float(self.bundle.fault_model.predict_proba(X)[0, 1])
        p_noise = float(self.bundle.noise_model.predict_proba(X)[0, 1])
        inf_time = time.perf_counter() - t0

        oracle_flagged = bool(feats["stat_p_value"] < eff_oracle.alpha)
        ml_fault = p_fault >= self.fault_threshold
        ml_noise = p_noise >= self.noise_threshold

        if not oracle_flagged and not ml_fault:
            triage = "CLEAN_PASS"
        elif oracle_flagged and ml_fault:
            triage = "CONFIRMED_FAULT"
        elif oracle_flagged and not ml_fault and ml_noise:
            # Never silently discard or relabel an oracle anomaly as harmless: surface for review
            triage = "LIKELY_NOISE_REVIEW"
        else:
            triage = "ML_FAULT_SUSPECT"

        return FilterDecision(
            oracle_flagged_anomaly=oracle_flagged,
            oracle_p_value=float(feats["stat_p_value"]),
            ml_fault_probability=p_fault,
            ml_noise_probability=p_noise,
            ml_predicted_faulty=ml_fault,
            ml_predicted_noisy=ml_noise,
            triage_label=triage,
            suppressed_without_review=False,
            inference_time_s=float(inf_time),
        )
