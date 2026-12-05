"""The device boundary of the backend.

A real device talks over UART and is wired up by the user; the backend only knows
this interface. MockDevice simulates one until the real hardware arrives.
"""

import time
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
    "beam": "2F80ED",
}


class Device(Protocol):
    def state(self) -> dict: ...

    def apply(self, params: dict) -> None: ...


class MockDevice:
    """Simulated device: holds its parameters in memory and answers after a short delay.

    `set_failed` simulates the device being unreachable, as the real one would be over
    a broken UART link; while failed, `apply` raises DeviceUnavailable.
    """

    def __init__(self, params: dict | None = None, apply_delay_s: float = 0.3):
        self._params = dict(params) if params is not None else dict(DEFAULTS)
        self._apply_delay_s = apply_delay_s
        self._failed = False

    def state(self) -> dict:
        return dict(self._params)

    def apply(self, params: dict) -> None:
        if self._failed:
            raise DeviceUnavailable("device did not answer")
        if self._apply_delay_s:
            time.sleep(self._apply_delay_s)
        self._params.update(params)

    def set_failed(self, failed: bool) -> None:
        self._failed = failed
