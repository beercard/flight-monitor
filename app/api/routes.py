"""Endpoints REST de la API."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from loguru import logger
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import SearchAlreadyRunningError
from app.database.session import get_db
from app.models.alert import Alert
from app.models.daily_best import DailyBest
from app.models.flight import Flight
from app.schemas.flight import (
    AlertOut,
    DailyBestOut,
    FlightOut,
    SearchRunResult,
    StatsOut,
)
from app.services.stats_service import StatsService

router = APIRouter(prefix="/api", tags=["api"])


def _apply_flight_filters(
    stmt,
    origin: str | None,
    destination: str | None,
    provider: str | None,
    airline: str | None,
    month: str | None,
    max_price: float | None,
    q: str | None,
):
    if origin:
        stmt = stmt.where(Flight.origin == origin.upper())
    if destination:
        stmt = stmt.where(Flight.destination == destination.upper())
    if provider:
        stmt = stmt.where(Flight.provider == provider)
    if airline:
        stmt = stmt.where(Flight.airline.ilike(f"%{airline}%"))
    if month:
        try:
            year_s, month_s = month.split("-")
            year, mon = int(year_s), int(month_s)
        except ValueError as exc:
            raise HTTPException(422, detail="month debe tener formato YYYY-MM") from exc
        start = date(year, mon, 1)
        end = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)
        stmt = stmt.where(Flight.departure_date >= start, Flight.departure_date < end)
    if max_price is not None:
        stmt = stmt.where(Flight.price <= max_price)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(
            or_(
                Flight.airline.ilike(pattern),
                Flight.provider.ilike(pattern),
                Flight.origin.ilike(pattern),
                Flight.destination.ilike(pattern),
            )
        )
    return stmt


@router.get("/search", response_model=list[FlightOut])
def search_flights(
    db: Session = Depends(get_db),
    origin: str | None = None,
    destination: str | None = None,
    provider: str | None = None,
    airline: str | None = None,
    month: str | None = Query(default=None, description="YYYY-MM"),
    max_price: float | None = Query(default=None, ge=0),
    q: str | None = Query(default=None, description="busqueda de texto libre"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> list[Flight]:
    """Busqueda filtrable sobre el historico de vuelos."""
    stmt = _apply_flight_filters(
        select(Flight), origin, destination, provider, airline, month, max_price, q
    )
    stmt = stmt.order_by(Flight.price.asc()).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars().all())


@router.post("/search/run", response_model=SearchRunResult, status_code=202)
def run_search(background_tasks: BackgroundTasks) -> SearchRunResult:
    """Dispara manualmente la busqueda diaria (corre en segundo plano)."""

    def _job() -> None:
        from app.database.session import session_scope
        from app.services.search_service import SearchService

        try:
            with session_scope() as db:
                SearchService().run_daily_search(db)
        except SearchAlreadyRunningError:
            logger.warning("Busqueda manual ignorada: ya hay una en ejecucion")
        except Exception:  # noqa: BLE001
            logger.exception("La busqueda manual fallo")

    background_tasks.add_task(_job)
    return SearchRunResult(status="accepted", message="Busqueda iniciada en segundo plano")


@router.get("/flights", response_model=list[FlightOut])
def list_flights(
    db: Session = Depends(get_db),
    search_date: date | None = None,
    origin: str | None = None,
    destination: str | None = None,
    provider: str | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> list[Flight]:
    """Historico de vuelos, mas reciente primero."""
    stmt = select(Flight)
    if search_date:
        stmt = stmt.where(Flight.search_date == search_date)
    if origin:
        stmt = stmt.where(Flight.origin == origin.upper())
    if destination:
        stmt = stmt.where(Flight.destination == destination.upper())
    if provider:
        stmt = stmt.where(Flight.provider == provider)
    stmt = stmt.order_by(Flight.created_at.desc()).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars().all())


@router.get("/best", response_model=list[DailyBestOut])
def get_best(
    db: Session = Depends(get_db),
    day: date | None = Query(default=None, description="por defecto, el ultimo ranking"),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[DailyBest]:
    """Ranking de mejores ofertas del dia (segun score)."""
    if day is None:
        day = db.execute(
            select(DailyBest.date).order_by(DailyBest.date.desc()).limit(1)
        ).scalar_one_or_none()
        if day is None:
            return []
    stmt = (
        select(DailyBest)
        .where(DailyBest.date == day)
        .order_by(DailyBest.rank.asc())
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


@router.get("/alerts", response_model=list[AlertOut])
def get_alerts(
    db: Session = Depends(get_db),
    alert_type: str | None = Query(default=None, alias="type"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Alert]:
    """Alertas generadas, mas recientes primero."""
    stmt = select(Alert)
    if alert_type:
        stmt = stmt.where(Alert.type == alert_type)
    stmt = stmt.order_by(Alert.created_at.desc()).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars().all())


@router.get("/stats", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)) -> StatsOut:
    """KPIs, historico de precios y catalogos para los filtros del dashboard."""
    return StatsService().get_stats(db)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
