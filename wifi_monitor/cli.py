"""Command-line entry point for wifi_monitor."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from .config import MonitorConfig, parse_args
from .monitor import PingMonitor


def run_monitor(config: MonitorConfig) -> None:
    """Execute either passive monitoring or bufferbloat workflow."""

    if config.bufferbloat:
        from bufferbloat_test import BufferbloatTest

        test = BufferbloatTest(
            ping_target=config.target,
            run_label=config.run_label,
            output_dir=config.output_dir,
        )

        test.run_full_test(
            idle_duration=config.idle_duration,
            test_duration=config.test_duration,
            test_download=not config.skip_download,
            test_upload=not config.skip_upload,
        )
        return

    monitor = PingMonitor(
        target=config.target,
        interval=config.interval,
        output_dir=config.output_dir,
        run_label=config.run_label,
    )
    monitor.spike_threshold_ms = config.spike_threshold

    monitor.run(duration_seconds=config.duration)


def main(argv: Optional[list[str]] = None) -> None:
    """Parse arguments and launch the monitor."""

    config = parse_args(argv)

    # Ensure output directory exists; PingMonitor will also create it, but doing
    # it here keeps the behavior consistent across bufferbloat and monitor modes.
    Path(config.output_dir).mkdir(parents=True, exist_ok=True)

    run_monitor(config)

