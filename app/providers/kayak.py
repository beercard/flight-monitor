"""Kayak via RapidAPI (host configurable con KAYAK_API_HOST)."""

from __future__ import annotations

from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.schemas.flight import FlightOffer


class KayakProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "kayak"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.kayak_api_key)

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        url = f"https://{self.settings.kayak_api_host}/flights/search"
        params = {
            "origin": origin,
            "destination": destination,
            "departureDate": departure_date.isoformat(),
            "returnDate": return_date.isoformat(),
            "cabinClass": "economy",
            "adults": "1",
            "currency": self.settings.currency,
        }
        headers = {
            "x-rapidapi-key": self.settings.kayak_api_key,
            "x-rapidapi-host": self.settings.kayak_api_host,
        }
        response = client.get(url, params=params, headers=headers)
        response.raise_for_status()
        payload = response.json()
        results = payload.get("results") or payload.get("data") or []

        offers: list[FlightOffer] = []
        for item in results:
            price = self._safe_float(
                item.get("price") or (item.get("priceInfo") or {}).get("amount")
            )
            if price <= 0:
                continue
            baggage = item.get("baggage") or {}
            checked = self._safe_int(baggage.get("checkedBags"), default=0)
            offers.append(
                FlightOffer(
                    provider=self.name,
                    origin=origin,
                    destination=destination,
                    departure_date=departure_date,
                    return_date=return_date,
                    price=price,
                    currency=self.settings.currency,
                    airline=str(item.get("airline") or item.get("carrierName") or "N/D"),
                    stops=self._safe_int(item.get("stops")),
                    duration_minutes=self._safe_int(
                        item.get("durationMinutes") or item.get("duration")
                    ),
                    cabin="economy",
                    baggage_included=checked > 0,
                    baggage_kg=23 if checked > 0 else 0,
                    max_layover_minutes=self._safe_int(item.get("maxLayoverMinutes")),
                    booking_url=str(item.get("deepLink") or item.get("bookingUrl") or ""),
                    fare_class=str(item.get("fareClass") or "economy"),
                )
            )
        return offers
