"""The device boundary of the backend.

A real device talks over UART and is wired up by the user; the backend only knows
this interface. MockDevice simulates one until the real hardware arrives.
"""

from typing import Protocol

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
    """Simulated device: holds its parameters in memory and answers at once."""

    def __init__(self, params: dict | None = None):
        self._params = dict(params) if params is not None else dict(DEFAULTS)

    def state(self) -> dict:
        return dict(self._params)

    def apply(self, params: dict) -> None:
        self._params.update(params)
