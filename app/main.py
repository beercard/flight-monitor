"""Punto de entrada de la aplicacion FastAPI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app import __version__
from app.api import dashboard, routes
from app.core.config import get_settings
from app.core.exceptions import FlightMonitorError
from app.core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging()
    logger.info("Iniciando {} v{} ({})", settings.app_name, __version__, settings.environment)
    if settings.scheduler_enabled:
        from app.scheduler.jobs import start_scheduler

        start_scheduler()
    yield
    if settings.scheduler_enabled:
        from app.scheduler.jobs import shutdown_scheduler

        shutdown_scheduler()
    logger.info("Aplicacion detenida")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Monitoreo automatico de vuelos Sudamerica - Japon",
        lifespan=lifespan,
    )

    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    app.include_router(routes.router)
    app.include_router(dashboard.router)

    @app.exception_handler(FlightMonitorError)
    async def domain_error_handler(_: Request, exc: FlightMonitorError) -> JSONResponse:
        logger.error("Error de dominio: {}", exc)
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    return app


app = create_app()
