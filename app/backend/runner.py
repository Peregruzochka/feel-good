import threading
import time

import uvicorn

from app.backend.server import create_app

_STARTUP_TIMEOUT_S = 10


class ServerHandle:
    """Running uvicorn server bound to a resolved local port."""

    def __init__(self, port: int, server: uvicorn.Server, thread: threading.Thread):
        self.port = port
        self._server = server
        self._thread = thread

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=_STARTUP_TIMEOUT_S)


def start_server(port: int = 0) -> ServerHandle:
    """Start serving the app on 127.0.0.1. Port 0 asks the OS for a free port."""
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + _STARTUP_TIMEOUT_S
    while not server.started:
        if time.monotonic() > deadline:
            server.should_exit = True
            raise RuntimeError("backend failed to start within timeout")
        time.sleep(0.05)

    bound_port = server.servers[0].sockets[0].getsockname()[1]
    return ServerHandle(bound_port, server, thread)
