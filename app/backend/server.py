from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app() -> FastAPI:
    app = FastAPI(title="Feel Good")
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
