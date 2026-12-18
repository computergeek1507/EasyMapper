"""Entry point: serves the API and, once built, the React UI on 127.0.0.1."""
from __future__ import annotations

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api import router

import sys

# the built page: beside the code when packaged (EasyMapper.exe), else frontend/dist in the repository
UI_DIST = (Path(sys._MEIPASS) / "frontend_dist" if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parents[2] / "frontend" / "dist")


def create_app() -> FastAPI:
    app = FastAPI(title="EasyMapper")
    app.include_router(router)
    if UI_DIST.is_dir():
        app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")
    return app


app = create_app()


def run() -> None:
    # Bound to loopback on purpose: the API reads and writes arbitrary local paths.
    port = int(os.environ.get("SEQMAPPER_PORT", "8765"))
    uvicorn.run("seqmapper.main:app", host="127.0.0.1", port=port)


if __name__ == "__main__":
    run()
