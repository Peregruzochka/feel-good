"""The device boundary of the backend.

A real device talks over UART and is wired up by the user; the backend only knows
this interface. MockDevice simulates one until the real hardware arrives.

The device owns two things: its parameters (read and written over REST) and the
marks of the head reaching an extreme of its swing (fanned out over WebSocket).
Statuses are the backend's own, not the device's.
"""

import threading
import time
from queue import Empty, SimpleQueue
from typing import Protocol


class DeviceUnavailable(Exception):
    """The device did not answer."""


# The prototype's starting values, agreed as the defaults the device reports on start.
DEFAULTS = {
    "period": 2.4,
    "tail": 72,
    "vibration": [20, 80],
    "volume": [20, 80],
    "audio": "sea",
    "beam": "F08030",
}


class Device(Protocol):
    def state(self) -> dict: ...

    def apply(self, params: dict) -> None: ...

    def drain_marks(self) -> list[dict]: ...

    def is_connected(self) -> bool: ...


def _half_ms(period_s: float) -> float:
    """One sweep from the left extreme to the right one, in milliseconds."""
    return period_s * 500


def _mark(edge: str, ts_ms: float) -> dict:
    """The wire shape of an extreme-position mark, as the WebSocket carries it."""
    return {"type": "mark", "edge": edge, "ts": round(ts_ms)}


class MockDevice:
    """Simulated device: holds its parameters in memory and answers after a short delay.

    Once asked for marks, the head swings between the strip's extremes at the current
    period and every extreme produces a mark carrying the server epoch milliseconds
    of the moment it stands for. `set_failed` simulates the device being unreachable,
    as the real one would be over a broken UART link; while failed, `apply` raises
    DeviceUnavailable.
    """

    def __init__(self, params: dict | None = None, apply_delay_s: float = 0.3, tick_s: float = 0.02):
        self._params = dict(params) if params is not None else dict(DEFAULTS)
        self._apply_delay_s = apply_delay_s
        self._failed = False
        self._marks: SimpleQueue = SimpleQueue()
        self._tick_s = tick_s
        self._lock = threading.Lock()
        # The anchor is the extreme the head last stood at: its edge and epoch time (ms).
        self._half_ms = _half_ms(self._params["period"])
        self._anchor_ts_ms = 0.0
        self._anchor_edge = "left"
        self._swinging: threading.Thread | None = None

    def state(self) -> dict:
        return dict(self._params)

    def apply(self, params: dict) -> None:
        if self._failed:
            raise DeviceUnavailable("device did not answer")
        if self._apply_delay_s:
            time.sleep(self._apply_delay_s)
        with self._lock:
            self._params.update(params)
            if self._swinging is not None and "period" in params:
                self._reswing(params["period"])

    def drain_marks(self) -> list[dict]:
        """Every mark accumulated since the previous call; the first call starts the swing."""
        if self._swinging is None:
            self._start_swing()
        marks = []
        while True:
            try:
                marks.append(self._marks.get_nowait())
            except Empty:
                return marks

    def set_failed(self, failed: bool) -> None:
        self._failed = failed

    def is_connected(self) -> bool:
        return not self._failed

    def _start_swing(self) -> None:
        # The swing opens at the left extreme, so the first mark anchors the phase at once.
        # The tempo is read here, not kept from construction: params may have changed
        # while nobody was watching the marks yet.
        with self._lock:
            now = time.time() * 1000
            self._half_ms = _half_ms(self._params["period"])
            self._anchor_ts_ms = now
            self._anchor_edge = "left"
        self._marks.put(_mark("left", now))
        self._swinging = threading.Thread(target=self._swing, name="mock-device-swing", daemon=True)
        self._swinging.start()

    def _swing(self) -> None:
        """Advance the anchor to every extreme that has come due since the last tick.

        Marks carry the scheduled epoch time of their extreme, not the moment this
        loop noticed it, so neighbouring marks stay exactly half a period apart.
        """
        while True:
            time.sleep(self._tick_s)
            now = time.time() * 1000
            due = []
            with self._lock:
                while self._anchor_ts_ms + self._half_ms <= now:
                    self._anchor_edge = "right" if self._anchor_edge == "left" else "left"
                    self._anchor_ts_ms += self._half_ms
                    due.append(_mark(self._anchor_edge, self._anchor_ts_ms))
            # An unreachable link is not a stopped motor: the timeline keeps
            # advancing (marks stay half a period apart on reconnect), the
            # broken link just does not deliver them.
            if not self._failed:
                for mark in due:
                    self._marks.put(mark)

    def _reswing(self, period: float) -> None:
        """Stretch the timeline to the new period keeping the head where it stands.

        The head's fraction of a half-sweep is what carries over, so the picture on
        screen never jumps when the device takes up a new tempo.
        """
        new_half_ms = _half_ms(period)
        now = time.time() * 1000
        phase = (now - self._anchor_ts_ms) / self._half_ms  # half-cycles past the anchor
        self._anchor_ts_ms = now - phase * new_half_ms
        self._half_ms = new_half_ms
