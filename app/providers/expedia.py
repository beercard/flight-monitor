"""Expedia via RapidAPI (host configurable con EXPEDIA_API_HOST)."""

from __future__ import annotations

from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.schemas.flight import FlightOffer


class ExpediaProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "expedia"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.expedia_api_key)

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        url = f"https://{self.settings.expedia_api_host}/flights/search-roundtrip"
        params = {
            "origin": origin,
            "destination": destination,
            "departureDate": departure_date.isoformat(),
            "returnDate": return_date.isoformat(),
            "cabinClass": "COACH",
            "adults": "1",
            "currency": self.settings.currency,
        }
        headers = {
            "x-rapidapi-key": self.settings.expedia_api_key,
            "x-rapidapi-host": self.settings.expedia_api_host,
        }
        response = client.get(url, params=params, headers=headers)
        response.raise_for_status()
        payload = response.json()
        listings = (payload.get("data") or {}).get("flights", []) or payload.get(
            "flights", []
        ) or []

        offers: list[FlightOffer] = []
        for item in listings:
            price = self._safe_float(
                (item.get("price") or {}).get("total") or item.get("totalPrice")
            )
            if price <= 0:
                continue
            baggage = item.get("baggageAllowance") or {}
            checked_kg = self._safe_int(baggage.get("checkedKg"), default=0)
            offers.append(
                FlightOffer(
                    provider=self.name,
                    origin=origin,
                    destination=destination,
                    departure_date=departure_date,
                    return_date=return_date,
                    price=price,
                    currency=self.settings.currency,
                    airline=str(item.get("airlineName") or item.get("carrier") or "N/D"),
                    stops=self._safe_int(item.get("stops") or item.get("stopCount")),
                    duration_minutes=self._safe_int(
                        item.get("durationMinutes") or item.get("totalDuration")
                    ),
                    cabin="economy",
                    baggage_included=checked_kg > 0,
                    baggage_kg=checked_kg,
                    max_layover_minutes=self._safe_int(item.get("maxLayoverMinutes")),
                    booking_url=str(item.get("deepLink") or "https://www.expedia.com.ar/Vuelos"),
                    fare_class=str(item.get("fareType") or "economy"),
                )
            )
        return offers
