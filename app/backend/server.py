import asyncio
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app.backend.device import Device, DeviceUnavailable, MockDevice
from app.resources import static_dir

StatusState = Literal["sending", "ready", "error"]

READY_ON_CONNECT = "Устройство готово"
SENDING = "Сохраняю параметры…"
SENT = "Параметры сохранены"
UNAVAILABLE = "Не сохранено: устройство недоступно"

# Marks come due every half period; polling well under that keeps the fan-out tight.
MARK_POLL_S = 0.02
# The connection state changes rarely; a one-second poll is cheap and every change
# is pushed to clients exactly once, by this poll and by nothing else.
CONNECTION_POLL_S = 1.0


def _status(state: StatusState, message: str) -> dict:
    return {"type": "status", "state": state, "message": message}


def _connection(connected: bool) -> dict:
    return {"type": "connection", "connected": connected}


class Broadcaster:
    """Fan device messages out to every connected WebSocket client, remembering the last status.

    Statuses go through `publish_status` and only they shape what a fresh client is
    told on connect; marks fan out through `publish` and never become the snapshot.
    """

    def __init__(self):
        self._queues: set[asyncio.Queue] = set()
        self._last_status: dict | None = None

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        self._queues.discard(queue)

    def publish(self, message: dict) -> None:
        logger.info("WS -> {} clients: {}", len(self._queues), message)
        for queue in self._queues:
            queue.put_nowait(message)

    def publish_status(self, message: dict) -> None:
        self._last_status = message
        self.publish(message)

    def snapshot(self, fallback: dict) -> dict:
        """The status a fresh client should see now: the last published one, or the fallback."""
        return self._last_status if self._last_status is not None else fallback

    @property
    def client_count(self) -> int:
        return len(self._queues)


def create_app(device: Device | None = None) -> FastAPI:
    device = device if device is not None else MockDevice()
    broadcaster = Broadcaster()
    app = FastAPI(title="Feel Good")

    @app.get("/device/state")
    async def read_state() -> dict:
        state = device.state()
        logger.info("GET /device/state -> {}", state)
        return state

    @app.get("/device/connection")
    async def read_connection() -> dict:
        return _connection(device.is_connected())

    @app.post("/device/connection")
    async def set_connection(message: dict) -> dict:
        connected = message.get("connected")
        if not isinstance(connected, bool):
            raise HTTPException(status_code=422, detail="`connected` must be a boolean")
        logger.info("POST /device/connection <- {}", connected)
        device.set_failed(not connected)
        # The push belongs to the poller alone; this answer is already the new truth.
        return _connection(connected)

    @app.post("/device/params")
    async def apply_params(params: dict) -> dict:
        logger.info("POST /device/params <- {}", params)
        broadcaster.publish_status(_status("sending", SENDING))
        try:
            await asyncio.to_thread(device.apply, params)
        except DeviceUnavailable:
            logger.warning("POST /device/params failed: device unavailable")
            broadcaster.publish_status(_status("error", UNAVAILABLE))
            raise HTTPException(status_code=503, detail=UNAVAILABLE)
        broadcaster.publish_status(_status("ready", SENT))
        logger.info("POST /device/params -> ok, device state now {}", device.state())
        return {"ok": True}

    mark_pump: asyncio.Task | None = None

    def ensure_mark_pump() -> None:
        """Start draining the device's marks to clients once, on the first connection."""
        nonlocal mark_pump
        if mark_pump is not None:
            return

        async def pump() -> None:
            # The loop lives as long as the event loop does; uvicorn's shutdown ends both.
            while True:
                await asyncio.sleep(MARK_POLL_S)
                try:
                    marks = device.drain_marks()
                except Exception:
                    logger.exception("mark pump stopped: the device raised")
                    return
                for mark in marks:
                    broadcaster.publish(mark)

        mark_pump = asyncio.create_task(pump())

    connection_poll: asyncio.Task | None = None

    def ensure_connection_poll() -> None:
        """Start watching the device's connection once, on the first client."""
        nonlocal connection_poll
        if connection_poll is not None:
            return

        async def poll() -> None:
            connected = device.is_connected()
            while True:
                await asyncio.sleep(CONNECTION_POLL_S)
                now_connected = device.is_connected()
                if now_connected != connected:
                    connected = now_connected
                    broadcaster.publish(_connection(connected))

        connection_poll = asyncio.create_task(poll())

    @app.websocket("/ws")
    async def ws_status(websocket: WebSocket) -> None:
        await websocket.accept()
        queue = broadcaster.subscribe()
        ensure_mark_pump()
        ensure_connection_poll()
        logger.info("WS client connected ({} total)", broadcaster.client_count)
        try:
            # A client must learn the actual status even if nothing happens for a while.
            await websocket.send_json(broadcaster.snapshot(_status("ready", READY_ON_CONNECT)))
            # The connection state rides right behind it: the indicator starts from the truth.
            await websocket.send_json(_connection(device.is_connected()))
            while True:
                await websocket.send_json(await queue.get())
        except WebSocketDisconnect:
            pass
        finally:
            broadcaster.unsubscribe(queue)
            logger.info("WS client disconnected ({} total)", broadcaster.client_count)

    app.mount("/", StaticFiles(directory=static_dir(), html=True), name="static")
    return app
