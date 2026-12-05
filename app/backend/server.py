import asyncio
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app.backend.device import Device, DeviceUnavailable, MockDevice

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

StatusState = Literal["sending", "ready", "error"]

READY_ON_CONNECT = "Устройство готово"
SENDING = "Отправляю настройки на устройство…"
SENT = "Настройки отправлены на устройство"
UNAVAILABLE = "Устройство не отвечает. Проверьте, что оно подключено, и отправьте настройки ещё раз."


def _status(state: StatusState, message: str) -> dict:
    return {"type": "status", "state": state, "message": message}


class StatusBroadcaster:
    """Fan device status out to every connected WebSocket client, remembering the last one."""

    def __init__(self):
        self._queues: set[asyncio.Queue] = set()
        self._last: dict | None = None

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._queues.discard(queue)

    def publish(self, message: dict) -> None:
        self._last = message
        logger.info("WS status -> {} clients: {}", len(self._queues), message)
        for queue in self._queues:
            queue.put_nowait(message)

    def snapshot(self, fallback: dict) -> dict:
        """The status a fresh client should see now: the last published one, or the fallback."""
        return self._last if self._last is not None else fallback

    @property
    def client_count(self) -> int:
        return len(self._queues)


def create_app(device: Device | None = None) -> FastAPI:
    device = device if device is not None else MockDevice()
    broadcaster = StatusBroadcaster()
    app = FastAPI(title="Feel Good")

    @app.get("/device/state")
    async def read_state() -> dict:
        state = device.state()
        logger.info("GET /device/state -> {}", state)
        return state

    @app.post("/device/params")
    async def apply_params(params: dict) -> dict:
        logger.info("POST /device/params <- {}", params)
        broadcaster.publish(_status("sending", SENDING))
        try:
            await asyncio.to_thread(device.apply, params)
        except DeviceUnavailable:
            logger.warning("POST /device/params failed: device unavailable")
            broadcaster.publish(_status("error", UNAVAILABLE))
            raise HTTPException(status_code=503, detail=UNAVAILABLE)
        broadcaster.publish(_status("ready", SENT))
        logger.info("POST /device/params -> ok, device state now {}", device.state())
        return {"ok": True}

    @app.websocket("/ws")
    async def ws_status(websocket: WebSocket) -> None:
        await websocket.accept()
        queue = broadcaster.subscribe()
        logger.info("WS client connected ({} total)", broadcaster.client_count)
        try:
            # A client must learn the actual status even if nothing happens for a while.
            await websocket.send_json(broadcaster.snapshot(_status("ready", READY_ON_CONNECT)))
            while True:
                await websocket.send_json(await queue.get())
        except WebSocketDisconnect:
            pass
        finally:
            broadcaster.unsubscribe(queue)
            logger.info("WS client disconnected ({} total)", broadcaster.client_count)

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
