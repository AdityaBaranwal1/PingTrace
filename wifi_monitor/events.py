"""Windows adapter event polling for Wi-Fi diagnostics."""

from __future__ import annotations

import threading
import time
from typing import Dict, List, Optional

try:
    import win32evtlog  # type: ignore[import]

    HAS_WIN32_EVTLOG = True
except ImportError:  # pragma: no cover - optional dependency
    HAS_WIN32_EVTLOG = False


class AdapterEventMonitor:
    """Background poller for Wi-Fi adapter events on Windows."""

    def __init__(self, poll_interval: float = 5.0, quiet_interval: float = 15.0) -> None:
        self.poll_interval = poll_interval
        self.quiet_interval = quiet_interval
        self._lock = threading.Lock()
        self._events: List[Dict[str, float]] = []
        self._last_record = 0
        self._thread: Optional[threading.Thread] = None
        self._running = False

    # --------------------------------------------------------------------- #
    # Lifecycle
    # --------------------------------------------------------------------- #
    def start(self) -> bool:
        """Launch the background poller if event logging is available."""

        if not HAS_WIN32_EVTLOG or self._running:
            return False

        self._running = True
        self._thread = threading.Thread(
            target=self._poll_loop,
            daemon=True,
            name="AdapterEventMonitor",
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        """Terminate the poller thread."""

        if not self._running:
            return

        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        self._thread = None

    # --------------------------------------------------------------------- #
    # Public API
    # --------------------------------------------------------------------- #
    def get_recent_summary(self, since_seconds: Optional[float] = None) -> Dict[str, object]:
        """Return a summary of adapter events observed recently."""

        if not HAS_WIN32_EVTLOG:
            return _empty_summary()

        time_threshold = time.time() - (since_seconds if since_seconds else self.poll_interval * 2)
        matching_events: List[Dict[str, object]] = []

        with self._lock:
            for event in self._events:
                if event["time"] >= time_threshold:
                    matching_events.append(event)

        if not matching_events:
            return _empty_summary()

        summary = _empty_summary()
        summary["event_count"] = len(matching_events)
        event_types = [event["type"] for event in matching_events]
        summary["event_types"] = ",".join(event_types)

        for event_type in event_types:
            if event_type == "disconnect":
                summary["disconnect"] = True
            elif event_type == "reconnect":
                summary["reconnect"] = True
            elif event_type == "driver_error":
                summary["driver_error"] = True
            elif event_type == "adapter_reset":
                summary["adapter_reset"] = True

        details = []
        if summary["disconnect"]:
            details.append("DISCONNECT")
        if summary["reconnect"]:
            details.append("RECONNECT")
        if summary["driver_error"]:
            details.append("DRIVER_ERROR")
        if summary["adapter_reset"]:
            details.append("ADAPTER_RESET")

        summary["event_details"] = " | ".join(details) if details else "minor"
        return summary

    def trigger_poll(self) -> None:
        """Force a fresh poll for events immediately."""

        if not HAS_WIN32_EVTLOG or not self._running:
            return

        try:
            events = self._query_event_log_incremental()
        except Exception:
            return

        if events:
            with self._lock:
                self._events.extend(events)
                self._events = self._events[-100:]

    # --------------------------------------------------------------------- #
    # Internal helpers
    # --------------------------------------------------------------------- #
    def _poll_loop(self) -> None:
        current_interval = self.poll_interval
        silent_cycles = 0

        while self._running:
            time.sleep(current_interval)
            if not self._running:
                break

            try:
                events = self._query_event_log_incremental()
            except Exception:
                continue

            if events:
                with self._lock:
                    self._events.extend(events)
                    self._events = self._events[-100:]
                silent_cycles = 0
                current_interval = self.poll_interval
            else:
                silent_cycles += 1
                if silent_cycles > 24:  # about two minutes with 5s interval
                    current_interval = self.quiet_interval

    def _query_event_log_incremental(self) -> List[Dict[str, object]]:
        if not HAS_WIN32_EVTLOG:
            return []

        # Event IDs we care about (Intel/ASUS WiFi 6E)
        WLAN_DISCONNECT = 8003
        WLAN_CONNECT = 8001
        WLAN_FAILURE = 8002
        DRIVER_ERROR = 5002
        ADAPTER_RESET = 5001

        new_events: List[Dict[str, object]] = []

        hand = None
        try:
            try:
                hand = win32evtlog.OpenEventLog(None, "Microsoft-Windows-WLAN-AutoConfig/Operational")
            except Exception:
                hand = win32evtlog.OpenEventLog(None, "System")

            flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ

            while True:
                events = win32evtlog.ReadEventLog(hand, flags, 0)
                if not events:
                    break

                for event in events:
                    if event.RecordNumber <= self._last_record:
                        return new_events

                    event_type = None
                    if event.EventID == WLAN_DISCONNECT:
                        event_type = "disconnect"
                    elif event.EventID == WLAN_CONNECT:
                        event_type = "reconnect"
                    elif event.EventID in (WLAN_FAILURE, DRIVER_ERROR):
                        event_type = "driver_error"
                    elif event.EventID == ADAPTER_RESET:
                        event_type = "adapter_reset"

                    if event_type:
                        timestamp = time.mktime(event.TimeGenerated.timetuple())
                        new_events.append(
                            {
                                "time": timestamp,
                                "type": event_type,
                                "record": event.RecordNumber,
                            }
                        )

                self._last_record = events[-1].RecordNumber

        finally:
            if hand is not None:
                win32evtlog.CloseEventLog(hand)

        return new_events


def _empty_summary() -> Dict[str, object]:
    return {
        "event_count": 0,
        "event_types": "",
        "event_details": "",
        "disconnect": False,
        "reconnect": False,
        "driver_error": False,
        "adapter_reset": False,
    }


__all__ = ["AdapterEventMonitor", "HAS_WIN32_EVTLOG"]

