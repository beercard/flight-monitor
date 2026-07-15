"""Trip.com via RapidAPI (host configurable con TRIPCOM_API_HOST)."""

from __future__ import annotations

from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.schemas.flight import FlightOffer


class TripComProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "tripcom"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.tripcom_api_key)

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        url = f"https://{self.settings.tripcom_api_host}/flights/search-roundtrip"
        params = {
            "from": origin,
            "to": destination,
            "departDate": departure_date.isoformat(),
            "returnDate": return_date.isoformat(),
            "cabin": "ECONOMY",
            "adults": "1",
            "currency": self.settings.currency,
        }
        headers = {
            "x-rapidapi-key": self.settings.tripcom_api_key,
            "x-rapidapi-host": self.settings.tripcom_api_host,
        }
        response = client.get(url, params=params, headers=headers)
        response.raise_for_status()
        payload = response.json()
        itineraries = (payload.get("data") or {}).get("itineraries", []) or payload.get(
            "itineraries", []
        ) or []

        offers: list[FlightOffer] = []
        for itin in itineraries:
            price_info = itin.get("price") or {}
            price = self._safe_float(price_info.get("totalPrice") or price_info.get("raw"))
            if price <= 0:
                continue
            baggage_info = itin.get("baggage") or {}
            baggage_kg = self._safe_int(baggage_info.get("checkedWeightKg"), default=0)
            offers.append(
                FlightOffer(
                    provider=self.name,
                    origin=origin,
                    destination=destination,
                    departure_date=departure_date,
                    return_date=return_date,
                    price=price,
                    currency=self.settings.currency,
                    airline=str(itin.get("airlineName") or itin.get("airline") or "N/D"),
                    stops=self._safe_int(itin.get("stopCount") or itin.get("stops")),
                    duration_minutes=self._safe_int(
                        itin.get("totalDurationMinutes") or itin.get("duration")
                    ),
                    cabin="economy",
                    baggage_included=baggage_kg > 0,
                    baggage_kg=baggage_kg,
                    max_layover_minutes=self._safe_int(itin.get("maxLayoverMinutes")),
                    booking_url=str(itin.get("deepLink") or "https://www.trip.com/flights/"),
                    fare_class=str(itin.get("fareClass") or "economy"),
                )
            )
        return offers
