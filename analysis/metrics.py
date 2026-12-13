"""Statistical and mutation testing metrics with confidence intervals."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Mapping, Sequence

import numpy as np
from scipy import stats


@dataclass
class ClassificationMetrics:
    """Binary detection confusion-matrix metrics for mutant vs. equivalent discrimination."""

    tp: int
    tn: int
    fp: int
    fn: int
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    false_negative_rate: float
    accuracy_ci_low: float
    accuracy_ci_high: float
    recall_ci_low: float = 0.0
    recall_ci_high: float = 0.0
    fpr_ci_low: float = 0.0
    fpr_ci_high: float = 0.0

    def to_dict(self) -> dict[str, float | int]:
        """Serialize metrics to a dictionary."""
        return asdict(self)


def total_variation_distance(p: Mapping[str, float], q: Mapping[str, float]) -> float:
    """Compute Total Variation Distance: TV(P, Q) = 0.5 * sum_x |P(x) - Q(x)|."""
    keys = set(p.keys()) | set(q.keys())
    return float(0.5 * sum(abs(float(p.get(k, 0.0)) - float(q.get(k, 0.0))) for k in keys))


def mutation_score(killed: int, valid: int, confirmed_equivalent: int = 0) -> float:
    """Compute Mutation Score = (Killed / (Valid - Confirmed Equivalent)) * 100."""
    denom = int(valid) - int(confirmed_equivalent)
    if denom <= 0:
        return 0.0
    return float((int(killed) / float(denom)) * 100.0)


def mutation_detection_rate(killed: int, non_equivalent_valid: int) -> float:
    """Compute fraction of killable (non-equivalent, valid) mutants detected."""
    if non_equivalent_valid <= 0:
        return 0.0
    return float(killed / float(non_equivalent_valid))


def wilson_confidence_interval(
    successes: int,
    trials: int,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Compute the Wilson score confidence interval for a binomial proportion."""
    if trials <= 0:
        return (0.0, 0.0)
    z = float(stats.norm.ppf(1.0 - (1.0 - confidence) / 2.0))
    p_hat = successes / float(trials)
    denom = 1.0 + (z**2) / trials
    center = (p_hat + (z**2) / (2.0 * trials)) / denom
    half_width = (
        z * math.sqrt((p_hat * (1.0 - p_hat) + (z**2) / (4.0 * trials)) / trials)
    ) / denom
    return (max(0.0, center - half_width), min(1.0, center + half_width))


def mean_confidence_interval(
    values: Sequence[float],
    confidence: float = 0.95,
) -> tuple[float, float, float]:
    """Compute sample mean and two-sided Student-t confidence interval."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        return (0.0, 0.0, 0.0)
    mean_val = float(np.mean(arr))
    if arr.size == 1:
        return (mean_val, mean_val, mean_val)
    se = float(stats.sem(arr))
    if se == 0.0:
        return (mean_val, mean_val, mean_val)
    h = float(se * stats.t.ppf((1.0 + confidence) / 2.0, df=arr.size - 1))
    return (mean_val, mean_val - h, mean_val + h)


def shot_efficiency(detection_accuracy: float, shots: int) -> float:
    """Compute detection accuracy per 1,000 measurement shots."""
    if shots <= 0:
        return 0.0
    return float(detection_accuracy / (shots / 1000.0))


def compute_classification_metrics(
    tp: int,
    tn: int,
    fp: int,
    fn: int,
    confidence: float = 0.95,
) -> ClassificationMetrics:
    """Compute detection accuracy, precision, recall, F1, FPR, FNR, and Wilson CI."""
    total = tp + tn + fp + fn
    accuracy = (tp + tn) / float(total) if total > 0 else 0.0
    precision = tp / float(tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / float(tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (
        (2.0 * precision * recall) / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    fpr = fp / float(fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / float(fn + tp) if (fn + tp) > 0 else 0.0
    ci_low, ci_high = wilson_confidence_interval(tp + tn, total, confidence=confidence)
    rec_low, rec_high = wilson_confidence_interval(tp, tp + fn, confidence=confidence)
    fpr_low, fpr_high = wilson_confidence_interval(fp, fp + tn, confidence=confidence)

    return ClassificationMetrics(
        tp=int(tp),
        tn=int(tn),
        fp=int(fp),
        fn=int(fn),
        accuracy=float(accuracy),
        precision=float(precision),
        recall=float(recall),
        f1_score=float(f1),
        false_positive_rate=float(fpr),
        false_negative_rate=float(fnr),
        accuracy_ci_low=float(ci_low),
        accuracy_ci_high=float(ci_high),
        recall_ci_low=float(rec_low),
        recall_ci_high=float(rec_high),
        fpr_ci_low=float(fpr_low),
        fpr_ci_high=float(fpr_high),
    )
