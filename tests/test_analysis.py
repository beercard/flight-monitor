"""Pruebas de AnalysisService contra una base SQLite en memoria."""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.models.alert import AlertType
from app.models.flight import Flight
from app.services.analysis_service import AnalysisService
from tests.conftest import make_offer

TODAY = date(2026, 7, 14)


def seed_flight(db: Session, price: float, search_date: date) -> Flight:
    flight = Flight(
        provider="google_flights",
        search_date=search_date,
        origin="EZE",
        destination="NRT",
        departure_date=date(2027, 3, 10),
        return_date=date(2027, 3, 31),
        price=price,
        currency="USD",
        airline="LATAM",
        stops=1,
        duration_minutes=1800,
        baggage="23kg despachado incluido",
        baggage_kg=23,
        max_layover_minutes=180,
        booking_url="",
        fare_class="economy",
    )
    db.add(flight)
    db.commit()
    return flight


def test_no_history_returns_empty_analysis(db: Session) -> None:
    analysis = AnalysisService().analyze(db, make_offer(price=1500.0), TODAY)
    assert analysis.previous_price is None
    assert analysis.historical_min is None
    assert not analysis.is_new_historical_min
    assert not analysis.dropped_over_threshold
    assert not analysis.is_error_fare


def test_price_drop_over_100_detected(db: Session) -> None:
    seed_flight(db, 1600.0, date(2026, 7, 13))
    analysis = AnalysisService().analyze(db, make_offer(price=1450.0), TODAY)
    assert analysis.previous_price == 1600.0
    assert analysis.variation_abs == -150.0
    assert analysis.dropped_over_threshold


def test_small_drop_not_alerted(db: Session) -> None:
    seed_flight(db, 1500.0, date(2026, 7, 13))
    analysis = AnalysisService().analyze(db, make_offer(price=1450.0), TODAY)
    assert not analysis.dropped_over_threshold


def test_new_historical_min_detected(db: Session) -> None:
    seed_flight(db, 1500.0, date(2026, 7, 10))
    seed_flight(db, 1400.0, date(2026, 7, 12))
    analysis = AnalysisService().analyze(db, make_offer(price=1350.0), TODAY)
    assert analysis.historical_min == 1400.0
    assert analysis.is_new_historical_min


def test_error_fare_below_60_percent_of_avg(db: Session) -> None:
    for day, price in [(1, 2000.0), (2, 2000.0), (3, 2000.0)]:
        seed_flight(db, price, date(2026, 7, day))
    analysis = AnalysisService().analyze(db, make_offer(price=1000.0), TODAY)
    assert analysis.is_error_fare  # 1000 < 2000 * 0.6


def test_history_excludes_current_run(db: Session) -> None:
    seed_flight(db, 900.0, TODAY)  # mismo dia: no debe contar como historico
    analysis = AnalysisService().analyze(db, make_offer(price=1500.0), TODAY)
    assert analysis.previous_price is None


def test_build_alerts_creates_rows(db: Session) -> None:
    seed_flight(db, 2000.0, date(2026, 7, 10))
    seed_flight(db, 1900.0, date(2026, 7, 13))
    service = AnalysisService()
    offer = make_offer(price=1000.0)
    analysis = service.analyze(db, offer, TODAY)
    flight = seed_flight(db, 1000.0, TODAY)

    alerts = service.build_alerts(db, offer, analysis, flight.id)
    db.commit()

    types = {a.type for a in alerts}
    assert AlertType.PRICE_DROP in types
    assert AlertType.NEW_HISTORICAL_MIN in types
    assert AlertType.ERROR_FARE in types
