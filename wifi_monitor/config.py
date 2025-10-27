"""Configuration helpers for the wifi_monitor package."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Optional


@dataclass
class MonitorConfig:
    """Normalized configuration for ping monitoring and bufferbloat tests."""

    target: str = "8.8.8.8"
    interval: float = 1.0
    duration: Optional[int] = None
    output_dir: str = "logs"
    spike_threshold: float = 50.0
    run_label: str = ""

    # Bufferbloat options
    bufferbloat: bool = False
    test_duration: int = 60
    idle_duration: int = 10
    skip_download: bool = False
    skip_upload: bool = False


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the monitor CLI."""

    parser = argparse.ArgumentParser(
        description="Monitor ping latency, detect spikes, and optionally run bufferbloat tests.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Monitor WiFi for 1 hour
  python ping_monitor.py --duration 3600

  # Monitor with sub-second interval for detailed analysis
  python ping_monitor.py --interval 0.5 --duration 1800

  # Run bufferbloat test with reduced duration
  python ping_monitor.py --bufferbloat --test-duration 30
        """,
    )

    parser.add_argument(
        "--target",
        default="8.8.8.8",
        help="IP or hostname to ping (default: 8.8.8.8).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Seconds between pings (default: 1.0).",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=None,
        help="How long to run in seconds; default runs until interrupted.",
    )
    parser.add_argument(
        "--output-dir",
        default="logs",
        help="Directory for log files (default: logs).",
    )
    parser.add_argument(
        "--spike-threshold",
        type=float,
        default=50.0,
        help="Spike threshold in ms above rolling average (default: 50).",
    )
    parser.add_argument(
        "--run-label",
        default="",
        help="Optional label for this run; included in output filenames.",
    )

    bufferbloat = parser.add_argument_group("bufferbloat test options")
    bufferbloat.add_argument(
        "--bufferbloat",
        action="store_true",
        help="Run active bufferbloat test instead of passive monitoring.",
    )
    bufferbloat.add_argument(
        "--test-duration",
        type=int,
        default=60,
        help="Download/upload load duration in seconds (default: 60).",
    )
    bufferbloat.add_argument(
        "--idle-duration",
        type=int,
        default=10,
        help="Baseline idle measurement duration in seconds (default: 10).",
    )
    bufferbloat.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip download phase during bufferbloat testing.",
    )
    bufferbloat.add_argument(
        "--skip-upload",
        action="store_true",
        help="Skip upload phase during bufferbloat testing.",
    )

    return parser


def parse_args(argv: Optional[list[str]] = None) -> MonitorConfig:
    """Parse CLI arguments into a MonitorConfig."""

    parser = build_parser()
    args = parser.parse_args(argv)

    return MonitorConfig(
        target=args.target,
        interval=args.interval,
        duration=args.duration,
        output_dir=args.output_dir,
        spike_threshold=args.spike_threshold,
        run_label=args.run_label,
        bufferbloat=args.bufferbloat,
        test_duration=args.test_duration,
        idle_duration=args.idle_duration,
        skip_download=args.skip_download,
        skip_upload=args.skip_upload,
    )

