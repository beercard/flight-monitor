"""Despegar.com via su API de afiliados (X-ApiKey)."""

from __future__ import annotations

from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.schemas.flight import FlightOffer


class DespegarProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "despegar"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.despegar_api_key)

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        url = f"{self.settings.despegar_api_url}/flights/itineraries"
        params = {
            "site": "AR",
            "from": origin,
            "to": destination,
            "departure_date": departure_date.isoformat(),
            "return_date": return_date.isoformat(),
            "adults": "1",
            "cabin_type": "ECONOMY",
            "currency": self.settings.currency,
        }
        headers = {"X-ApiKey": self.settings.despegar_api_key, "Accept": "application/json"}
        response = client.get(url, params=params, headers=headers)
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", []) or []

        offers: list[FlightOffer] = []
        for item in items:
            fare = ((item.get("price_detail") or {}).get("total_fare")) or item.get("price") or {}
            price = self._safe_float(fare.get("amount") if isinstance(fare, dict) else fare)
            if price <= 0:
                continue

            outbound = (item.get("outbound_choices") or [{}])[0]
            inbound = (item.get("inbound_choices") or [{}])[0]
            duration = self._safe_int(outbound.get("duration")) + self._safe_int(
                inbound.get("duration")
            )
            stops = max(
                self._safe_int(outbound.get("stops_count")),
                self._safe_int(inbound.get("stops_count")),
            )
            baggage = item.get("baggage_allowance") or {}
            checked_kg = self._safe_int(baggage.get("checked_weight_kg"), default=0)
            checked_included = checked_kg > 0 or bool(baggage.get("checked_included"))

            offers.append(
                FlightOffer(
                    provider=self.name,
                    origin=origin,
                    destination=destination,
                    departure_date=departure_date,
                    return_date=return_date,
                    price=price,
                    currency=self.settings.currency,
                    airline=str(item.get("validating_carrier_name") or "N/D"),
                    stops=stops,
                    duration_minutes=duration,
                    cabin="economy",
                    baggage_included=checked_included,
                    baggage_kg=checked_kg or (23 if checked_included else 0),
                    max_layover_minutes=self._safe_int(item.get("max_layover_minutes")),
                    booking_url=str(item.get("deep_link") or "https://www.despegar.com.ar/vuelos/"),
                    fare_class=str(item.get("fare_type") or "economy"),
                )
            )
        return offers
