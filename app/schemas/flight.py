"""DTOs Pydantic para ofertas, respuestas de API y analisis."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class FlightOffer(BaseModel):
    """Oferta normalizada devuelta por cualquier proveedor."""

    provider: str
    origin: str
    destination: str
    departure_date: date
    return_date: date
    price: float = Field(gt=0)
    currency: str = "USD"
    airline: str = ""
    stops: int = 0
    duration_minutes: int = 0
    cabin: str = "economy"
    baggage_included: bool = False
    baggage_kg: int = 0
    max_layover_minutes: int = 0
    booking_url: str = ""
    fare_class: str = "economy"

    @property
    def combination_key(self) -> str:
        return (
            f"{self.origin}-{self.destination}-"
            f"{self.departure_date.isoformat()}-{self.return_date.isoformat()}"
        )

    @property
    def baggage_label(self) -> str:
        if not self.baggage_included:
            return "no incluido"
        return f"{self.baggage_kg}kg despachado incluido"


class PriceAnalysis(BaseModel):
    """Resultado de comparar una oferta contra el historico de su combinacion."""

    combination_key: str
    current_price: float
    previous_price: float | None = None
    variation_abs: float | None = None
    variation_pct: float | None = None
    historical_min: float | None = None
    historical_max: float | None = None
    historical_avg: float | None = None
    is_new_historical_min: bool = False
    dropped_over_threshold: bool = False
    is_error_fare: bool = False


class FlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider: str
    search_date: date
    origin: str
    destination: str
    departure_date: date
    return_date: date
    price: Decimal
    currency: str
    airline: str
    stops: int
    duration_minutes: int
    baggage: str
    baggage_kg: int
    max_layover_minutes: int
    booking_url: str
    fare_class: str
    created_at: datetime


class DailyBestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date: date
    flight_id: int
    origin: str
    destination: str
    departure_date: date
    return_date: date
    price: Decimal
    score: Decimal
    rank: int
    flight: FlightOut


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    message: str
    flight_id: int | None
    origin: str
    destination: str
    departure_date: date
    return_date: date
    price: Decimal
    previous_price: Decimal | None
    notified: bool
    created_at: datetime


class StatsOut(BaseModel):
    total_flights: int
    total_searches: int
    min_price: float | None
    avg_price: float | None
    best_offer: DailyBestOut | None
    active_alerts: int
    last_run: str | None
    price_history: list[dict]
    providers: list[str]
    airlines: list[str]


class SearchRunResult(BaseModel):
    status: str
    message: str
    combinations_searched: int = 0
    offers_found: int = 0
    offers_saved: int = 0
    alerts_created: int = 0
