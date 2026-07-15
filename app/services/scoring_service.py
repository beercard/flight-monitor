"""Scoring 0-100 de ofertas: precio 45%, duracion 20%, escalas 20%, aerolinea 15%."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.schemas.flight import FlightOffer

# Calidad percibida de aerolineas (0-100). Valor por defecto: 60.
AIRLINE_QUALITY: dict[str, int] = {
    "ana": 95,
    "all nippon airways": 95,
    "japan airlines": 94,
    "jal": 94,
    "singapore airlines": 96,
    "qatar airways": 95,
    "emirates": 93,
    "cathay pacific": 90,
    "turkish airlines": 88,
    "air france": 85,
    "klm": 85,
    "lufthansa": 84,
    "british airways": 82,
    "iberia": 78,
    "american airlines": 75,
    "united airlines": 74,
    "delta air lines": 78,
    "delta": 78,
    "latam": 76,
    "latam airlines": 76,
    "aerolineas argentinas": 70,
    "air canada": 78,
    "copa airlines": 74,
    "avianca": 70,
    "ethiopian airlines": 72,
    "air china": 68,
    "china eastern": 65,
    "china southern": 65,
}

DEFAULT_AIRLINE_QUALITY = 60


def airline_quality(airline: str) -> int:
    """Calidad de la (o las) aerolineas de la oferta; promedio si hay varias."""
    names = [n.strip().lower() for n in airline.split(",") if n.strip()]
    if not names:
        return DEFAULT_AIRLINE_QUALITY
    scores = [AIRLINE_QUALITY.get(name, DEFAULT_AIRLINE_QUALITY) for name in names]
    return round(sum(scores) / len(scores))


class ScoringService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def score_offers(self, offers: list[FlightOffer]) -> list[tuple[FlightOffer, float]]:
        """Devuelve (oferta, score) ordenado de mejor a peor."""
        if not offers:
            return []

        prices = [o.price for o in offers]
        durations = [o.duration_minutes for o in offers if o.duration_minutes > 0]
        min_price, max_price = min(prices), max(prices)
        min_dur = min(durations) if durations else 0
        max_dur = max(durations) if durations else 0

        scored: list[tuple[FlightOffer, float]] = []
        for offer in offers:
            scored.append((offer, self._score(offer, min_price, max_price, min_dur, max_dur)))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored

    def _score(
        self,
        offer: FlightOffer,
        min_price: float,
        max_price: float,
        min_dur: int,
        max_dur: int,
    ) -> float:
        s = self.settings

        price_score = self._normalize_inverse(offer.price, min_price, max_price)
        duration_score = (
            self._normalize_inverse(offer.duration_minutes, min_dur, max_dur)
            if offer.duration_minutes > 0
            else 50.0
        )
        stops_score = {0: 100.0, 1: 70.0, 2: 40.0}.get(offer.stops, 0.0)
        airline_score = float(airline_quality(offer.airline))

        total = (
            price_score * s.score_weight_price
            + duration_score * s.score_weight_duration
            + stops_score * s.score_weight_stops
            + airline_score * s.score_weight_airline
        )
        return round(min(max(total, 0.0), 100.0), 2)

    @staticmethod
    def _normalize_inverse(value: float, minimum: float, maximum: float) -> float:
        """100 para el minimo, 0 para el maximo del conjunto."""
        if maximum <= minimum:
            return 100.0
        return (1 - (value - minimum) / (maximum - minimum)) * 100.0
