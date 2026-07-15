"""Fixtures de pruebas: SQLite en memoria y app sin scheduler."""

from __future__ import annotations

import os

# Debe configurarse ANTES de importar cualquier modulo de la app.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SCHEDULER_ENABLED", "false")
os.environ.setdefault("ANTHROPIC_API_KEY", "")
os.environ.setdefault("SERPAPI_API_KEY", "")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")
os.environ.setdefault("SMTP_HOST", "")

from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.schemas.flight import FlightOffer


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_offer(**overrides) -> FlightOffer:
    base = {
        "provider": "google_flights",
        "origin": "EZE",
        "destination": "NRT",
        "departure_date": date(2027, 3, 10),
        "return_date": date(2027, 3, 31),
        "price": 1500.0,
        "currency": "USD",
        "airline": "LATAM",
        "stops": 1,
        "duration_minutes": 1800,
        "cabin": "economy",
        "baggage_included": True,
        "baggage_kg": 23,
        "max_layover_minutes": 180,
        "booking_url": "https://example.com",
        "fare_class": "economy",
    }
    base.update(overrides)
    return FlightOffer(**base)
