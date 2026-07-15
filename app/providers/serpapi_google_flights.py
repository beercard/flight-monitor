"""Google Flights via SerpAPI (https://serpapi.com/google-flights-api)."""

from __future__ import annotations

from datetime import date

import httpx

from app.providers.base import BaseProvider
from app.schemas.flight import FlightOffer

_API_URL = "https://serpapi.com/search.json"


class SerpApiGoogleFlightsProvider(BaseProvider):
    @property
    def name(self) -> str:
        return "google_flights"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.serpapi_api_key)

    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        params = {
            "engine": "google_flights",
            "api_key": self.settings.serpapi_api_key,
            "departure_id": origin,
            "arrival_id": destination,
            "outbound_date": departure_date.isoformat(),
            "return_date": return_date.isoformat(),
            "type": "1",  # round trip
            "travel_class": "1",  # economy
            "currency": self.settings.currency,
            "hl": "es",
            "stops": "3",  # hasta 2 escalas
            "bags": "1",  # 1 valija despachada
        }
        response = client.get(_API_URL, params=params)
        response.raise_for_status()
        data = response.json()

        if "error" in data:
            # SerpAPI devuelve 200 con un campo error en algunos fallos.
            from app.core.exceptions import ProviderError

            raise ProviderError(self.name, str(data["error"]))

        offers: list[FlightOffer] = []
        for group_key in ("best_flights", "other_flights"):
            for item in data.get(group_key, []) or []:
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

        legs = item.get("flights", []) or []
        airlines = sorted({leg.get("airline", "") for leg in legs if leg.get("airline")})
        stops = max(len(legs) - 1, 0)

        layovers = item.get("layovers", []) or []
        max_layover = max(
            (self._safe_int(lay.get("duration")) for lay in layovers), default=0
        )

        # Con el parametro bags=1 los precios de Google Flights incluyen
        # 1 valija despachada; la franquicia tipica a Japon es de 23 kg.
        return FlightOffer(
            provider=self.name,
            origin=origin,
            destination=destination,
            departure_date=departure_date,
            return_date=return_date,
            price=price,
            currency=self.settings.currency,
            airline=", ".join(airlines) or "N/D",
            stops=stops,
            duration_minutes=self._safe_int(item.get("total_duration")),
            cabin="economy",
            baggage_included=True,
            baggage_kg=23,
            max_layover_minutes=max_layover,
            booking_url=item.get("booking_token", "")
            and f"https://www.google.com/travel/flights?tfs={item['booking_token']}"
            or "https://www.google.com/travel/flights",
            fare_class="economy",
        )
