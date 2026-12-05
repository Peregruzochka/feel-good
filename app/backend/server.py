from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app.backend.device import Device, MockDevice

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app(device: Device | None = None) -> FastAPI:
    device = device if device is not None else MockDevice()
    app = FastAPI(title="Feel Good")

    @app.get("/device/state")
    def read_state() -> dict:
        state = device.state()
        logger.info("GET /device/state -> {}", state)
        return state

    @app.post("/device/params")
    def apply_params(params: dict) -> dict:
        logger.info("POST /device/params <- {}", params)
        device.apply(params)
        logger.info("POST /device/params -> ok, device state now {}", device.state())
        return {"ok": True}

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
