"""Core ping monitoring implementation."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Deque, Dict, Optional, Tuple

from .events import AdapterEventMonitor, HAS_WIN32_EVTLOG
from .logging_utils import append_csv_row, init_csv, write_stats_report, write_summary_json
from .stats import calculate_stats, compute_success_rate, detect_spike
from . import system


class PingMonitor:
    """Continuously monitor ping latency, logging statistics and spikes."""

    def __init__(
        self,
        target: str = "8.8.8.8",
        interval: float = 1.0,
        output_dir: str = "logs",
        run_label: str = "",
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        self.target = target
        self.interval = interval
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.run_label = run_label

        self._stop_event = stop_event
        self._adapter_monitor = AdapterEventMonitor(poll_interval=5.0, quiet_interval=15.0)

        self.ping_times: Deque[float] = deque()
        self.timestamps: Deque[float] = deque()
        self.spike_events: list[Dict[str, float]] = []
        self.failures = 0
        self.successful_pings = 0

        self.spike_threshold_ms = 50.0
        self.window_size = 50

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        label_suffix = f"_{run_label}" if run_label else ""
        self.log_file = self.output_dir / f"ping_log_{timestamp}{label_suffix}.csv"
        self.stats_file = self.output_dir / f"ping_stats_{timestamp}{label_suffix}.txt"
        self.json_file = self.output_dir / f"run_summary_{timestamp}{label_suffix}.json"

        init_csv(self.log_file)

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def run(self, duration_seconds: Optional[int] = None) -> None:
        """Execute the monitoring loop until duration elapses or stop requested."""

        self._print_banner(duration_seconds)

        self._adapter_monitor.start()

        start_time = time.time()
        last_update = start_time
        update_interval = min(10, max(duration_seconds // 2 if duration_seconds else 10, 5))

        try:
            while True:
                if self._should_stop(duration_seconds, start_time):
                    break

                ping_ms, status = self._ping_host()
                elapsed = time.time() - start_time

                sys_stats = system.get_system_stats()
                wifi_stats = system.get_wifi_stats()
                adapter_events = self._adapter_monitor.get_recent_summary(since_seconds=self.interval * 2)

                if ping_ms is not None:
                    self._handle_successful_ping(
                        ping_ms,
                        status,
                        elapsed,
                        sys_stats,
                        wifi_stats,
                        adapter_events,
                    )
                else:
                    self._handle_failed_ping(
                        status,
                        elapsed,
                        sys_stats,
                        wifi_stats,
                        adapter_events,
                    )

                if time.time() - last_update >= update_interval:
                    self._print_status_update(elapsed)
                    last_update = time.time()

                if self._stop_event:
                    if self._stop_event.wait(self.interval):
                        break
                else:
                    time.sleep(self.interval)

        except KeyboardInterrupt:
            print("\n\nTest interrupted by user.")
        finally:
            self._adapter_monitor.stop()
            self._print_final_report()

    def stop(self) -> None:
        """Signal the monitor to stop early."""

        if self._stop_event:
            self._stop_event.set()

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _should_stop(self, duration_seconds: Optional[int], start_time: float) -> bool:
        if self._stop_event and self._stop_event.is_set():
            return True
        if duration_seconds is None:
            return False
        return (time.time() - start_time) > duration_seconds

    def _handle_successful_ping(
        self,
        ping_ms: float,
        status: str,
        elapsed: float,
        sys_stats: Dict[str, float],
        wifi_stats: Dict[str, float],
        adapter_events: Dict[str, object],
    ) -> None:
        self.ping_times.append(ping_ms)
        self.timestamps.append(elapsed)
        self.successful_pings += 1

        stats_snapshot = calculate_stats(self.ping_times)
        running_avg = stats_snapshot.get("avg", 0.0)

        is_spike = detect_spike(
            self.ping_times,
            current_ping=ping_ms,
            running_avg=running_avg,
            threshold_ms=self.spike_threshold_ms,
            window_size=self.window_size,
        )

        if is_spike:
            spike_entry = {
                "time": elapsed,
                "ping_ms": ping_ms,
                "avg_ms": running_avg,
                "spike_amount": ping_ms - running_avg,
            }
            self.spike_events.append(spike_entry)
            self._adapter_monitor.trigger_poll()

        append_csv_row(
            self.log_file,
            [
                datetime.now().isoformat(),
                f"{elapsed:.1f}",
                f"{ping_ms:.2f}",
                status,
                f"{running_avg:.2f}",
                f"{stats_snapshot.get('min', 0.0):.2f}",
                f"{stats_snapshot.get('max', 0.0):.2f}",
                "yes" if is_spike else "no",
                sys_stats.get("cpu_percent", ""),
                sys_stats.get("memory_percent", ""),
                wifi_stats.get("signal", ""),
                wifi_stats.get("ssid", ""),
                wifi_stats.get("channel", ""),
                adapter_events.get("event_count", 0),
                adapter_events.get("event_types", ""),
                adapter_events.get("event_details", ""),
            ],
        )

    def _handle_failed_ping(
        self,
        status: str,
        elapsed: float,
        sys_stats: Dict[str, float],
        wifi_stats: Dict[str, float],
        adapter_events: Dict[str, object],
    ) -> None:
        self.failures += 1

        append_csv_row(
            self.log_file,
            [
                datetime.now().isoformat(),
                f"{elapsed:.1f}",
                "N/A",
                status,
                "N/A",
                "N/A",
                "N/A",
                "no",
                sys_stats.get("cpu_percent", ""),
                sys_stats.get("memory_percent", ""),
                wifi_stats.get("signal", ""),
                wifi_stats.get("ssid", ""),
                wifi_stats.get("channel", ""),
                adapter_events.get("event_count", 0),
                adapter_events.get("event_types", ""),
                adapter_events.get("event_details", ""),
            ],
        )

    def _ping_host(self) -> Tuple[Optional[float], str]:
        """Execute a single ping command and parse the response."""

        try:
            result = subprocess.run(
                ["ping", "-n", "1", "-w", "5000", self.target],
                capture_output=True,
                text=True,
                timeout=10,
            )
        except Exception as exc:
            return None, f"ping_failed ({exc})"

        if result.returncode != 0:
            if "could not find host" in result.stdout.lower():
                return None, "host_not_found"
            if "request timed out" in result.stdout.lower():
                return None, "timeout"
            if "general failure" in result.stdout.lower():
                return None, "general_failure"
            return None, "error"

        pattern = re.compile(r"time[=<]([0-9]+(?:\.[0-9]+)?)ms", re.IGNORECASE)
        match = pattern.search(result.stdout)

        if not match:
            return None, "parse_error"

        try:
            return float(match.group(1)), "success"
        except ValueError:
            return None, "parse_error"

    # ------------------------------------------------------------------ #
    # Reporting
    # ------------------------------------------------------------------ #
    def _print_banner(self, duration_seconds: Optional[int]) -> None:
        print(f"\n{'=' * 70}")
        print("WiFi Ping Monitor")
        print(f"{'=' * 70}")
        print(f"Target: {self.target}")
        print(f"Interval: {self.interval}s")
        print(f"Log file: {self.log_file}")
        duration_msg = "Unlimited (Ctrl+C to stop)" if duration_seconds is None else f"{duration_seconds}s"
        print(f"Duration: {duration_msg}")
        print(f"Spike threshold: +{self.spike_threshold_ms}ms above running average")
        if HAS_WIN32_EVTLOG:
            print("Adapter event monitoring: ENABLED (background polling every 5s)")
        print(f"{'=' * 70}\n")

    def _print_status_update(self, elapsed: float) -> None:
        if not self.ping_times:
            return

        stats_snapshot = calculate_stats(self.ping_times)
        success_rate = compute_success_rate(self.successful_pings, self.failures)

        status_msg = (
            f"[{datetime.now().strftime('%H:%M:%S')}] {elapsed:.0f}s | "
            f"Pings: {self.successful_pings} | "
            f"Failures: {self.failures} | "
            f"Success: {success_rate:.1f}% | "
            f"Ping: {stats_snapshot['avg']:.1f}ms (min: {stats_snapshot['min']:.1f}, max: {stats_snapshot['max']:.1f}) | "
            f"Spikes detected: {len(self.spike_events)}"
        )
        print(status_msg, flush=True)

    def _print_final_report(self) -> None:
        if not self.ping_times:
            print("No ping data collected.")
            return

        stats_snapshot = calculate_stats(self.ping_times)
        success_rate = compute_success_rate(self.successful_pings, self.failures)

        print(f"\n{'=' * 70}")
        print("FINAL REPORT")
        print(f"{'=' * 70}")
        print(f"Total pings: {self.successful_pings}")
        print(f"Failed pings: {self.failures}")
        print(f"Success rate: {success_rate:.2f}%")
        print("\nLatency Statistics:")
        print(f"  Minimum: {stats_snapshot['min']:.2f}ms")
        print(f"  Maximum: {stats_snapshot['max']:.2f}ms")
        print(f"  Average: {stats_snapshot['avg']:.2f}ms")
        print(f"  Median: {stats_snapshot['median']:.2f}ms")
        print(f"  Std Dev: {stats_snapshot['stdev']:.2f}ms")
        print("\nSpike Detection:")
        print(f"  Spikes detected (>{self.spike_threshold_ms}ms above avg): {len(self.spike_events)}")

        if self.spike_events:
            print("\n  Top 5 worst spikes:")
            sorted_spikes = sorted(self.spike_events, key=lambda x: x["spike_amount"], reverse=True)[:5]
            for idx, spike in enumerate(sorted_spikes, 1):
                print(
                    f"    {idx}. Time: {spike['time']:.1f}s | "
                    f"Ping: {spike['ping_ms']:.1f}ms | "
                    f"Spike: +{spike['spike_amount']:.1f}ms"
                )

        print("\nLog files:")
        print(f"  CSV: {self.log_file}")
        print(f"  Stats: {self.stats_file}")
        print(f"  JSON: {self.json_file}")
        print(f"{'=' * 70}\n")

        self._persist_reports(stats_snapshot, success_rate)

    def _persist_reports(self, stats_snapshot: Dict[str, float], success_rate: float) -> None:
        duration_seconds = self.timestamps[-1] if self.timestamps else 0.0
        generated = datetime.now()

        sorted_spikes = sorted(self.spike_events, key=lambda x: x["spike_amount"], reverse=True)
        write_stats_report(
            self.stats_file,
            target=self.target,
            duration_seconds=duration_seconds,
            generated=generated,
            total_pings=self.successful_pings,
            failed_pings=self.failures,
            success_rate=success_rate,
            stats=stats_snapshot,
            spike_threshold=self.spike_threshold_ms,
            spike_events=sorted_spikes,
        )

        summary_stats = {
            "total_pings": self.successful_pings,
            "failed_pings": self.failures,
            "success_rate": success_rate,
            "min_latency_ms": stats_snapshot.get("min", 0.0),
            "max_latency_ms": stats_snapshot.get("max", 0.0),
            "avg_latency_ms": stats_snapshot.get("avg", 0.0),
            "median_latency_ms": stats_snapshot.get("median", 0.0),
            "stdev_latency_ms": stats_snapshot.get("stdev", 0.0),
            "spike_count": len(self.spike_events),
        }

        metadata = {
            "target": self.target,
            "interval": self.interval,
            "spike_threshold_ms": self.spike_threshold_ms,
            "run_label": self.run_label,
            "timestamp": generated.isoformat(),
            "duration_seconds": duration_seconds,
            "csv_file": str(self.log_file),
            "stats_file": str(self.stats_file),
        }

        write_summary_json(
            self.json_file,
            metadata=metadata,
            stats=summary_stats,
            spike_events=(
                {
                    "time_seconds": spike["time"],
                    "ping_ms": spike["ping_ms"],
                    "avg_ms": spike["avg_ms"],
                    "spike_amount_ms": spike["spike_amount"],
                }
                for spike in self.spike_events
            ),
        )


__all__ = ["PingMonitor"]

