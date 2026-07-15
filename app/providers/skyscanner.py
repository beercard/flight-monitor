"""Skyscanner via RapidAPI (host configurable con SKYSCANNER_API_HOST)."""

from __future__ import annotations

from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.schemas.flight import FlightOffer


class SkyscannerProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "skyscanner"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.skyscanner_api_key)

    def _headers(self) -> dict[str, str]:
        return {
            "x-rapidapi-key": self.settings.skyscanner_api_key,
            "x-rapidapi-host": self.settings.skyscanner_api_host,
        }

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        url = f"https://{self.settings.skyscanner_api_host}/flights/search-roundtrip"
        params = {
            "fromEntityId": origin,
            "toEntityId": destination,
            "departDate": departure_date.isoformat(),
            "returnDate": return_date.isoformat(),
            "cabinClass": "economy",
            "adults": "1",
            "currency": self.settings.currency,
            "market": "AR",
            "locale": "es-AR",
        }
        response = client.get(url, params=params, headers=self._headers())
        response.raise_for_status()
        payload = response.json()
        itineraries = (payload.get("data") or {}).get("itineraries", []) or []

        offers: list[FlightOffer] = []
        for itin in itineraries:
            offer = self._parse_itinerary(itin, origin, destination, departure_date, return_date)
            if offer is not None:
                offers.append(offer)
        return offers

    def _parse_itinerary(
        self,
        itin: dict,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> FlightOffer | None:
        price = self._safe_float((itin.get("price") or {}).get("raw"))
        if price <= 0:
            return None

        legs = itin.get("legs", []) or []
        stops = max((self._safe_int(leg.get("stopCount")) for leg in legs), default=0)
        duration = sum(self._safe_int(leg.get("durationInMinutes")) for leg in legs)
        airlines: set[str] = set()
        max_layover = 0
        for leg in legs:
            for carrier in ((leg.get("carriers") or {}).get("marketing") or []):
                if carrier.get("name"):
                    airlines.add(carrier["name"])
            segments = leg.get("segments", []) or []
            for prev, nxt in zip(segments, segments[1:]):
                layover = self._layover_minutes(prev.get("arrival"), nxt.get("departure"))
                max_layover = max(max_layover, layover)

        fare_policy = itin.get("farePolicy") or {}
        baggage_included = bool(fare_policy.get("hasCheckedBagIncluded", False))

        return FlightOffer(
            provider=self.name,
            origin=origin,
            destination=destination,
            departure_date=departure_date,
            return_date=return_date,
            price=price,
            currency=self.settings.currency,
            airline=", ".join(sorted(airlines)) or "N/D",
            stops=stops,
            duration_minutes=duration,
            cabin="economy",
            baggage_included=baggage_included,
            baggage_kg=23 if baggage_included else 0,
            max_layover_minutes=max_layover,
            booking_url=f"https://www.skyscanner.com.ar/transporte/vuelos/{origin.lower()}/{destination.lower()}/",
            fare_class="economy",
        )

    @staticmethod
    def _layover_minutes(arrival: str | None, departure: str | None) -> int:
        from datetime import datetime

        if not arrival or not departure:
            return 0
        try:
            arr = datetime.fromisoformat(arrival)
            dep = datetime.fromisoformat(departure)
            return max(int((dep - arr).total_seconds() // 60), 0)
        except ValueError:
            return 0
