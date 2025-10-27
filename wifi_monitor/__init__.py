"""wifi_monitor package exposing the core PingMonitor API and CLI."""

from .monitor import PingMonitor

__all__ = ["PingMonitor"]


def main() -> None:
    """Entry point for `python -m wifi_monitor`."""
    from .cli import main as cli_main

    cli_main()

