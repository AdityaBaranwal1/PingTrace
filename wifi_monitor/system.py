"""System and Wi-Fi adapter helpers for the ping monitor."""

from __future__ import annotations

import subprocess
from typing import Any, Dict

try:
    import psutil

    HAS_PSUTIL = True
except ImportError:  # pragma: no cover - optional dependency
    HAS_PSUTIL = False


def get_wifi_stats() -> Dict[str, Any]:
    """Return current Wi-Fi statistics on Windows systems."""

    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return {"ssid": None, "signal": None, "channel": None, "radio_type": None}

    if result.returncode != 0:
        return {"ssid": None, "signal": None, "channel": None, "radio_type": None}

    stats: Dict[str, Any] = {
        "ssid": None,
        "signal": None,
        "channel": None,
        "radio_type": None,
    }

    for line in result.stdout.splitlines():
        line = line.strip()
        if "SSID" in line and ":" in line and stats["ssid"] is None:
            stats["ssid"] = line.split(":", 1)[1].strip()
        elif "Signal" in line and ":" in line:
            signal_str = line.split(":", 1)[1].strip().replace("%", "")
            try:
                stats["signal"] = int(signal_str)
            except ValueError:
                pass
        elif "Channel" in line and ":" in line:
            try:
                stats["channel"] = int(line.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif "Radio type" in line and ":" in line:
            stats["radio_type"] = line.split(":", 1)[1].strip()

    return stats


def get_system_stats() -> Dict[str, Any]:
    """Return lightweight CPU and memory statistics."""

    if not HAS_PSUTIL:
        return {"cpu_percent": None, "memory_percent": None}

    try:
        return {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": psutil.virtual_memory().percent,
        }
    except Exception:
        return {"cpu_percent": None, "memory_percent": None}


__all__ = ["HAS_PSUTIL", "get_system_stats", "get_wifi_stats"]

