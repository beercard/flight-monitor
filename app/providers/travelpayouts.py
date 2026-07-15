"""Travelpayouts / Aviasales Data API (precios cacheados, gratuita y sin cuota mensual).

Es la fuente principal recomendada para cubrir TODAS las combinaciones diarias:
no tiene cuota mensual (solo rate limit por minuto) y para monitorear tendencias
de un viaje a meses vista el cache de 2-7 dias es suficiente.

Limitaciones de la fuente (documentadas):
  - No expone datos de equipaje: se asume la franquicia estandar de 23 kg de
    las aerolineas full-service en rutas a Japon.
  - No expone la duracion de cada escala: max_layover_minutes queda en 0.
"""

from __future__ import annotations

import time
from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.providers.iata import airline_name
from app.schemas.flight import FlightOffer

_API_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"


class TravelpayoutsProvider(BaseProvider):
    # Rate limit documentado: 300 req/min. Dejamos margen.
    _MIN_SECONDS_BETWEEN_REQUESTS = 0.25
    _last_request_ts: float = 0.0

    @property
    def name(self) -> str:
        return "travelpayouts"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.travelpayouts_token)

    def _throttle(self) -> None:
        elapsed = time.monotonic() - TravelpayoutsProvider._last_request_ts
        wait = self._MIN_SECONDS_BETWEEN_REQUESTS - elapsed
        if wait > 0:
            time.sleep(wait)
        TravelpayoutsProvider._last_request_ts = time.monotonic()

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        self._throttle()
        params = {
            "origin": origin,
            "destination": destination,
            "departure_at": departure_date.isoformat(),
            "return_at": return_date.isoformat(),
            "one_way": "false",
            "direct": "false",
            "unique": "false",
            "sorting": "price",
            "currency": self.settings.currency.lower(),
            "limit": "30",
        }
        headers = {"X-Access-Token": self.settings.travelpayouts_token}
        response = client.get(_API_URL, params=params, headers=headers)
        response.raise_for_status()
        payload = response.json()

        if payload.get("success") is False:
            from app.core.exceptions import ProviderError

            raise ProviderError(self.name, str(payload.get("error", "respuesta con error")))

        offers: list[FlightOffer] = []
        for item in payload.get("data", []) or []:
            offer = self._parse_item(item, origin, destination, departure_date, return_date)
            if offer is not None:
                offers.append(offer)
        return offers

    def _parse_item(
        self,
        item: dict,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> FlightOffer | None:
        price = self._safe_float(item.get("price"))
        if price <= 0:
            return None

        stops = max(
            self._safe_int(item.get("transfers")),
            self._safe_int(item.get("return_transfers")),
        )
        duration = self._safe_int(item.get("duration_to")) + self._safe_int(
            item.get("duration_back")
        )
        if duration <= 0:
            duration = self._safe_int(item.get("duration"))

        link = str(item.get("link") or "")
        booking_url = f"https://www.aviasales.com{link}" if link.startswith("/") else (
            link or "https://www.aviasales.com"
        )

        return FlightOffer(
            provider=self.name,
            origin=origin,
            destination=destination,
            departure_date=departure_date,
            return_date=return_date,
            price=price,
            currency=self.settings.currency,
            airline=airline_name(str(item.get("airline") or "N/D")),
            stops=stops,
            duration_minutes=duration,
            cabin="economy",
            # La Data API no expone equipaje: se asume franquicia estandar de
            # 23 kg de las aerolineas full-service en rutas largas a Japon.
            baggage_included=True,
            baggage_kg=23,
            max_layover_minutes=0,
            booking_url=booking_url,
            fare_class="economy",
        )
