"""Reusable analysis helpers for ping monitoring data."""

from __future__ import annotations

import csv
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional


@dataclass(frozen=True)
class PingRecord:
    elapsed_seconds: float
    ping_ms: Optional[float]
    status: str
    is_spike: bool


@dataclass
class BurstEvent:
    start_time: float
    end_time: float
    duration: float
    spike_count: int
    avg_ping: float
    max_ping: float

    def to_dict(self) -> dict:
        return {
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration": self.duration,
            "spike_count": self.spike_count,
            "avg_ping": self.avg_ping,
            "max_ping": self.max_ping,
        }


@dataclass
class PingStats:
    total_pings: int
    failed_pings: int
    success_rate: float
    min: float
    max: float
    avg: float
    median: float
    stdev: float
    p95: float
    p99: float
    spike_count: int
    duration: float

    def to_dict(self) -> dict:
        return {
            "total_pings": self.total_pings,
            "failed_pings": self.failed_pings,
            "success_rate": self.success_rate,
            "min": self.min,
            "max": self.max,
            "avg": self.avg,
            "median": self.median,
            "stdev": self.stdev,
            "p95": self.p95,
            "p99": self.p99,
            "spike_count": self.spike_count,
            "duration": self.duration,
        }


class PingRun:
    """Representation of a ping monitoring run loaded from CSV."""

    def __init__(self, path: Path, records: List[PingRecord]) -> None:
        self.path = path
        self.records = records

    @classmethod
    def from_csv(cls, path: str | Path) -> "PingRun":
        csv_path = Path(path)
        records: List[PingRecord] = []

        with open(csv_path, "r", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                try:
                    elapsed = float(row.get("elapsed_seconds", "0") or 0)
                except ValueError:
                    continue

                raw_ping = row.get("ping_ms", "N/A")
                ping_value: Optional[float]
                if raw_ping and raw_ping.upper() != "N/A":
                    try:
                        ping_value = float(raw_ping)
                    except ValueError:
                        ping_value = None
                else:
                    ping_value = None

                status = row.get("status", "unknown")
                is_spike = row.get("is_spike", "").lower() == "yes"

                records.append(PingRecord(elapsed, ping_value, status, is_spike))

        return cls(csv_path, records)

    # ------------------------------------------------------------------ #
    # Derived data
    # ------------------------------------------------------------------ #
    @property
    def latency_samples(self) -> List[float]:
        return [record.ping_ms for record in self.records if record.ping_ms is not None]

    @property
    def spike_samples(self) -> List[PingRecord]:
        return [record for record in self.records if record.ping_ms is not None and record.is_spike]

    @property
    def duration(self) -> float:
        if not self.records:
            return 0.0
        return self.records[-1].elapsed_seconds

    # ------------------------------------------------------------------ #
    # Analysis
    # ------------------------------------------------------------------ #
    def stats(self) -> PingStats:
        latencies = self.latency_samples
        failures = len(self.records) - len(latencies)

        if not latencies:
            return PingStats(
                total_pings=0,
                failed_pings=failures,
                success_rate=0.0,
                min=0.0,
                max=0.0,
                avg=0.0,
                median=0.0,
                stdev=0.0,
                p95=0.0,
                p99=0.0,
                spike_count=0,
                duration=self.duration,
            )

        return PingStats(
            total_pings=len(latencies),
            failed_pings=failures,
            success_rate=_success_rate(len(latencies), failures),
            min=min(latencies),
            max=max(latencies),
            avg=statistics.mean(latencies),
            median=statistics.median(latencies),
            stdev=statistics.stdev(latencies) if len(latencies) > 1 else 0.0,
            p95=_percentile(latencies, 95),
            p99=_percentile(latencies, 99),
            spike_count=len(self.spike_samples),
            duration=self.duration,
        )

    def burst_events(self, window_seconds: int = 15) -> List[BurstEvent]:
        spikes = self.spike_samples
        if not spikes:
            return []

        bursts: List[BurstEvent] = []
        current: List[PingRecord] = [spikes[0]]

        for spike in spikes[1:]:
            if spike.elapsed_seconds - current[-1].elapsed_seconds <= window_seconds:
                current.append(spike)
            else:
                _store_burst(current, bursts)
                current = [spike]

        _store_burst(current, bursts)
        return sorted(bursts, key=lambda burst: burst.max_ping, reverse=True)


# ---------------------------------------------------------------------- #
# Helpers
# ---------------------------------------------------------------------- #
def _store_burst(spikes: List[PingRecord], bursts: List[BurstEvent]) -> None:
    if len(spikes) <= 1:
        return

    pings = [spike.ping_ms for spike in spikes if spike.ping_ms is not None]
    if not pings:
        return

    bursts.append(
        BurstEvent(
            start_time=spikes[0].elapsed_seconds,
            end_time=spikes[-1].elapsed_seconds,
            duration=spikes[-1].elapsed_seconds - spikes[0].elapsed_seconds,
            spike_count=len(spikes),
            avg_ping=statistics.mean(pings),
            max_ping=max(pings),
        )
    )


def _percentile(data: Iterable[float], percentile: float) -> float:
    values = sorted(data)
    if not values:
        return 0.0
    index = int((percentile / 100) * len(values))
    index = min(index, len(values) - 1)
    return float(values[index])


def _success_rate(successful: int, failed: int) -> float:
    total = successful + failed
    if total == 0:
        return 0.0
    return (successful / total) * 100.0


__all__ = ["BurstEvent", "PingRecord", "PingRun", "PingStats"]

