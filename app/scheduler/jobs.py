"""Planificacion de la busqueda diaria con APScheduler."""

from __future__ import annotations

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from app.core.config import get_settings
from app.core.exceptions import FlightMonitorError
from app.database.session import session_scope

_scheduler: BackgroundScheduler | None = None

DAILY_JOB_ID = "daily_flight_search"


def run_daily_search_job() -> None:
    """Job programado: ejecuta la busqueda diaria completa."""
    from app.services.search_service import SearchService

    logger.info("Ejecutando job programado de busqueda diaria")
    try:
        with session_scope() as db:
            result = SearchService().run_daily_search(db)
            logger.info("Job finalizado: {}", result.message)
    except FlightMonitorError as exc:
        logger.error("Job de busqueda fallo: {}", exc)
    except Exception:  # noqa: BLE001 - el scheduler no debe morir nunca
        logger.exception("Error inesperado en el job de busqueda")


def start_scheduler() -> BackgroundScheduler:
    """Arranca el scheduler con el cron diario (09:00 America/Argentina/Buenos_Aires)."""
    global _scheduler
    settings = get_settings()
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    scheduler = BackgroundScheduler(timezone=settings.timezone)
    scheduler.add_job(
        run_daily_search_job,
        trigger=CronTrigger(
            hour=settings.schedule_hour,
            minute=settings.schedule_minute,
            timezone=settings.timezone,
        ),
        id=DAILY_JOB_ID,
        name="Busqueda diaria de vuelos",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=3600,
    )
    scheduler.start()
    _scheduler = scheduler
    logger.info(
        "Scheduler iniciado: busqueda diaria a las {:02d}:{:02d} ({})",
        settings.schedule_hour, settings.schedule_minute, settings.timezone,
    )
    return scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler detenido")
    _scheduler = None


def trigger_manual_run() -> None:
    """Encola una ejecucion inmediata (usada por el boton del dashboard)."""
    if _scheduler is None or not _scheduler.running:
        raise FlightMonitorError("el scheduler no esta activo")
    _scheduler.add_job(
        run_daily_search_job,
        id="manual_flight_search",
        name="Busqueda manual",
        replace_existing=True,
        max_instances=1,
    )
    logger.info("Busqueda manual encolada")
