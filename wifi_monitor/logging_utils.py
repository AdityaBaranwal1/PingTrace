"""I/O helpers for ping monitor logging and report generation."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, Sequence

CSV_HEADERS = [
    "timestamp",
    "elapsed_seconds",
    "ping_ms",
    "status",
    "running_avg_ms",
    "min_ms",
    "max_ms",
    "is_spike",
    "cpu_percent",
    "memory_percent",
    "wifi_signal",
    "wifi_ssid",
    "wifi_channel",
    "adapter_event_count",
    "adapter_event_types",
    "adapter_event_details",
]


def init_csv(path: Path) -> None:
    """Initialize a CSV log with headers."""

    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)


def append_csv_row(path: Path, row: Sequence[object]) -> None:
    """Append a single row of monitoring data."""

    with open(path, "a", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(row)


def write_stats_report(
    path: Path,
    *,
    target: str,
    duration_seconds: float,
    generated: datetime,
    total_pings: int,
    failed_pings: int,
    success_rate: float,
    stats: Dict[str, float],
    spike_threshold: float,
    spike_events: Sequence[Dict[str, float]],
) -> None:
    """Persist a human-readable analysis report."""

    with open(path, "w", encoding="utf-8") as handle:
        handle.write("WiFi PING MONITOR - ANALYSIS REPORT\n")
        handle.write("=" * 50 + "\n\n")
        handle.write(f"Test Target: {target}\n")
        handle.write(f"Test Duration: {duration_seconds:.1f} seconds\n")
        handle.write(f"Generated: {generated.isoformat()}\n\n")

        handle.write("PING STATISTICS:\n")
        handle.write("-" * 50 + "\n")
        handle.write(f"Total Pings: {total_pings}\n")
        handle.write(f"Failed Pings: {failed_pings}\n")
        handle.write(f"Success Rate: {success_rate:.2f}%\n\n")

        handle.write("LATENCY METRICS:\n")
        handle.write("-" * 50 + "\n")
        handle.write(f"Minimum Latency: {stats.get('min', 0.0):.2f}ms\n")
        handle.write(f"Maximum Latency: {stats.get('max', 0.0):.2f}ms\n")
        handle.write(f"Average Latency: {stats.get('avg', 0.0):.2f}ms\n")
        handle.write(f"Median Latency: {stats.get('median', 0.0):.2f}ms\n")
        handle.write(f"Std Deviation: {stats.get('stdev', 0.0):.2f}ms\n\n")

        handle.write("SPIKE ANALYSIS:\n")
        handle.write("-" * 50 + "\n")
        handle.write(f"Spike Threshold: +{spike_threshold}ms above average\n")
        handle.write(f"Total Spikes Detected: {len(spike_events)}\n")

        if spike_events:
            handle.write("\nTop 10 Spikes:\n")
            top_spikes = list(spike_events)[:10]
            for idx, spike in enumerate(top_spikes, 1):
                handle.write(
                    f"  {idx}. Time: {spike['time']:.1f}s | Ping: {spike['ping_ms']:.1f}ms | "
                    f"Spike: +{spike['spike_amount']:.1f}ms\n"
                )


def write_summary_json(
    path: Path,
    *,
    metadata: Dict[str, object],
    stats: Dict[str, float],
    spike_events: Iterable[Dict[str, float]],
) -> None:
    """Persist machine-readable summary data for later analysis."""

    summary = {
        "metadata": metadata,
        "statistics": stats,
        "spike_events": list(spike_events),
    }

    with open(path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)


__all__ = [
    "CSV_HEADERS",
    "append_csv_row",
    "init_csv",
    "write_stats_report",
    "write_summary_json",
]

