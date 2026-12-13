import copy
import sys
import threading
import time
from pathlib import Path

import uvicorn

from app.backend.server import create_app

HOST = "127.0.0.1"
_STARTUP_TIMEOUT_S = 10
_SHUTDOWN_JOIN_TIMEOUT_S = 10


def _uvicorn_logging() -> dict:
    """Uvicorn's default formatters auto-detect colors via stderr.isatty().

    A windowed exe has no stderr (it is None), so the detection crashes the
    startup; the colors are pinned off instead of detected.
    """
    config = copy.deepcopy(uvicorn.config.LOGGING_CONFIG)
    for formatter in config["formatters"].values():
        formatter["use_colors"] = False
    return config


class ServerHandle:
    """Running uvicorn server bound to a resolved local port."""

    def __init__(self, host: str, port: int, server: uvicorn.Server, thread: threading.Thread):
        self.host = host
        self.port = port
        self._server = server
        self._thread = thread

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=_SHUTDOWN_JOIN_TIMEOUT_S)


def _bound_port(server: uvicorn.Server) -> int:
    # uvicorn has no public API for the port resolved from a port-0 bind.
    return server.servers[0].sockets[0].getsockname()[1]


def _write_port_file(port: int) -> None:
    """A dev navigation aid: tools/device.py finds the backend through this file.

    Only a source checkout writes it: a frozen exe has neither the repo's tmp/
    nor the dev-CLI workflow around it.
    """
    if getattr(sys, "frozen", False):
        return
    port_file = Path(__file__).resolve().parent.parent.parent / "tmp" / "backend.port"
    port_file.parent.mkdir(exist_ok=True)
    port_file.write_text(str(port), encoding="ascii")


def start_server(port: int = 0) -> ServerHandle:
    """Start serving the app on 127.0.0.1. Port 0 asks the OS for a free port."""
    config = uvicorn.Config(create_app(), host=HOST, port=port, log_level="warning", log_config=_uvicorn_logging())
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + _STARTUP_TIMEOUT_S
    while not server.started:
        if time.monotonic() > deadline:
            server.should_exit = True
            raise RuntimeError("backend failed to start within timeout")
        time.sleep(0.05)

    port = _bound_port(server)
    _write_port_file(port)
    return ServerHandle(HOST, port, server, thread)
