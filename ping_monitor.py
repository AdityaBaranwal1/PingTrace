#!/usr/bin/env python3
"""Compatibility shim for the `wifi_monitor` package."""

from wifi_monitor import PingMonitor
from wifi_monitor.cli import main as _main

__all__ = ["PingMonitor", "main"]


def main() -> None:
    """Execute the wifi monitor command-line interface."""

    _main()


if __name__ == "__main__":
    main()
