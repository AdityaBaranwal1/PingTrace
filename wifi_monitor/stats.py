"""Statistical helpers for ping latency analysis."""

from __future__ import annotations

import statistics
from collections import deque
from typing import Deque, Dict, Iterable, List


def calculate_stats(samples: Iterable[float]) -> Dict[str, float]:
    """Compute basic statistics for the given latency samples."""

    values: List[float] = list(samples)
    if not values:
        return {}

    return {
        "min": min(values),
        "max": max(values),
        "avg": statistics.mean(values),
        "median": statistics.median(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else 0.0,
    }


def detect_spike(
    recent_samples: Deque[float],
    current_ping: float,
    running_avg: float,
    threshold_ms: float,
    window_size: int,
) -> bool:
    """Return True if the current ping exceeds the rolling threshold."""

    if len(recent_samples) < window_size:
        return False
    return (current_ping - running_avg) > threshold_ms


def compute_success_rate(successful: int, failed: int) -> float:
    """Return the percentage of successful pings."""

    total = successful + failed
    if total == 0:
        return 0.0
    return (successful / total) * 100.0


__all__ = ["calculate_stats", "compute_success_rate", "detect_spike"]

