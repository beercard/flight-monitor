"""Pruebas de los endpoints REST."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.flight import Flight


def seed(db: Session) -> None:
    for provider, price, origin in [
        ("google_flights", 1500.0, "EZE"),
        ("skyscanner", 1400.0, "EZE"),
        ("kayak", 1900.0, "ASU"),
    ]:
        db.add(
            Flight(
                provider=provider,
                search_date=date(2026, 7, 14),
                origin=origin,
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
                max_layover_minutes=200,
                booking_url="https://example.com",
                fare_class="economy",
            )
        )
    db.commit()


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_flights_empty(client: TestClient) -> None:
    response = client.get("/api/flights")
    assert response.status_code == 200
    assert response.json() == []


def test_search_filters_by_origin(client: TestClient, db: Session) -> None:
    seed(db)
    response = client.get("/api/search", params={"origin": "eze"})
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all(f["origin"] == "EZE" for f in data)
    # Ordenado por precio ascendente
    assert data[0]["price"] <= data[1]["price"]


def test_search_filters_by_max_price(client: TestClient, db: Session) -> None:
    seed(db)
    response = client.get("/api/search", params={"max_price": 1450})
    assert response.status_code == 200
    assert [f["provider"] for f in response.json()] == ["skyscanner"]


def test_search_invalid_month_returns_422(client: TestClient, db: Session) -> None:
    response = client.get("/api/search", params={"month": "marzo"})
    assert response.status_code == 422


def test_best_empty(client: TestClient) -> None:
    response = client.get("/api/best")
    assert response.status_code == 200
    assert response.json() == []


def test_alerts_empty(client: TestClient) -> None:
    response = client.get("/api/alerts")
    assert response.status_code == 200
    assert response.json() == []


def test_stats(client: TestClient, db: Session) -> None:
    seed(db)
    response = client.get("/api/stats")
    assert response.status_code == 200
    stats = response.json()
    assert stats["total_flights"] == 3
    assert stats["min_price"] == 1400.0
    assert set(stats["providers"]) == {"google_flights", "skyscanner", "kayak"}
    assert len(stats["price_history"]) == 2  # EZE-NRT y ASU-NRT


def test_run_search_returns_accepted(client: TestClient) -> None:
    response = client.post("/api/search/run")
    assert response.status_code == 202
    assert response.json()["status"] == "accepted"


def test_dashboard_renders(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Flight Monitor" in response.text
