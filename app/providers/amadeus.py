"""Amadeus Self-Service API (Flight Offers Search v2).

Fuente de datos GDS real (400+ aerolineas) con informacion de equipaje.
Free tier: ~2.000 busquedas/mes, por eso este proveedor respeta un limite
diario configurable (AMADEUS_DAILY_LIMIT) y el orquestador rota las
combinaciones que le toca consultar cada dia.
"""

from __future__ import annotations

import re
import time
from datetime import date, datetime

import httpx

from app.core.exceptions import ProviderError
from app.providers.base import BaseProvider
from app.providers.iata import airline_name
from app.schemas.flight import FlightOffer

_HOSTS = {
    "test": "https://test.api.amadeus.com",
    "production": "https://api.amadeus.com",
}

_DURATION_RE = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?")


def parse_iso_duration(value: str) -> int:
    """'PT26H35M' -> minutos."""
    match = _DURATION_RE.fullmatch(value or "")
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    return hours * 60 + minutes


class AmadeusProvider(BaseProvider):
    _token: str | None = None
    _token_expires_at: float = 0.0

    @property
    def name(self) -> str:
        return "amadeus"

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.amadeus_api_key and self.settings.amadeus_api_secret)

    @property
    def daily_request_limit(self) -> int:
        return self.settings.amadeus_daily_limit

    @property
    def _base_url(self) -> str:
        return _HOSTS.get(self.settings.amadeus_env, _HOSTS["test"])

    # ------------------------------------------------------------------
    # OAuth2 client credentials (token cacheado a nivel de clase)
    # ------------------------------------------------------------------
    def _get_token(self, client: httpx.Client) -> str:
        if AmadeusProvider._token and time.monotonic() < AmadeusProvider._token_expires_at:
            return AmadeusProvider._token

        response = client.post(
            f"{self._base_url}/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.settings.amadeus_api_key,
                "client_secret": self.settings.amadeus_api_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise ProviderError(self.name, "no se pudo obtener el token OAuth2")
        AmadeusProvider._token = token
        # Renovamos 60 s antes del vencimiento real (~1800 s).
        AmadeusProvider._token_expires_at = (
            time.monotonic() + self._safe_int(payload.get("expires_in"), 1800) - 60
        )
        return token

    # ------------------------------------------------------------------
    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        token = self._get_token(client)
        response = client.get(
            f"{self._base_url}/v2/shopping/flight-offers",
            params={
                "originLocationCode": origin,
                "destinationLocationCode": destination,
                "departureDate": departure_date.isoformat(),
                "returnDate": return_date.isoformat(),
                "adults": "1",
                "travelClass": "ECONOMY",
                "currencyCode": self.settings.currency,
                "nonStop": "false",
                "max": "10",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code == 401:
            # Token vencido en el borde: se renueva una vez y se reintenta.
            AmadeusProvider._token = None
            token = self._get_token(client)
            response = client.get(
                str(response.request.url), headers={"Authorization": f"Bearer {token}"}
            )
        response.raise_for_status()
        payload = response.json()

        offers: list[FlightOffer] = []
        for item in payload.get("data", []) or []:
            offer = self._parse_offer(item, origin, destination, departure_date, return_date)
            if offer is not None:
                offers.append(offer)
        return offers

    # ------------------------------------------------------------------
    def _parse_offer(
        self,
        item: dict,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> FlightOffer | None:
        price = self._safe_float((item.get("price") or {}).get("grandTotal"))
        if price <= 0:
            return None

        itineraries = item.get("itineraries", []) or []
        duration = sum(parse_iso_duration(i.get("duration", "")) for i in itineraries)
        stops = max(
            (len(i.get("segments", []) or []) - 1 for i in itineraries), default=0
        )
        max_layover = max(
            (self._max_layover(i.get("segments", []) or []) for i in itineraries),
            default=0,
        )

        carriers = sorted(
            {
                airline_name(seg.get("carrierCode", ""))
                for i in itineraries
                for seg in i.get("segments", []) or []
                if seg.get("carrierCode")
            }
        )

        baggage_included, baggage_kg, cabin = self._parse_fare_details(item)

        return FlightOffer(
            provider=self.name,
            origin=origin,
            destination=destination,
            departure_date=departure_date,
            return_date=return_date,
            price=price,
            currency=self.settings.currency,
            airline=", ".join(carriers) or "N/D",
            stops=stops,
            duration_minutes=duration,
            cabin=cabin,
            baggage_included=baggage_included,
            baggage_kg=baggage_kg,
            max_layover_minutes=max_layover,
            booking_url="https://www.amadeus.com",
            fare_class=cabin,
        )

    @staticmethod
    def _max_layover(segments: list[dict]) -> int:
        max_minutes = 0
        for prev, nxt in zip(segments, segments[1:]):
            arrival = (prev.get("arrival") or {}).get("at")
            departure = (nxt.get("departure") or {}).get("at")
            if not arrival or not departure:
                continue
            try:
                delta = datetime.fromisoformat(departure) - datetime.fromisoformat(arrival)
                max_minutes = max(max_minutes, int(delta.total_seconds() // 60))
            except ValueError:
                continue
        return max(max_minutes, 0)

    def _parse_fare_details(self, item: dict) -> tuple[bool, int, str]:
        """Extrae equipaje incluido (kg) y cabina de travelerPricings."""
        traveler_pricings = item.get("travelerPricings", []) or []
        if not traveler_pricings:
            return False, 0, "economy"

        fare_details = traveler_pricings[0].get("fareDetailsBySegment", []) or []
        cabin = "economy"
        min_kg: int | None = None
        for detail in fare_details:
            cabin = str(detail.get("cabin", "ECONOMY")).lower()
            bags = detail.get("includedCheckedBags") or {}
            weight = self._safe_int(bags.get("weight"))
            quantity = self._safe_int(bags.get("quantity"))
            if weight > 0:
                kg = weight
            elif quantity > 0:
                # Sistema por piezas: 1 pieza estandar = 23 kg.
                kg = 23
            else:
                kg = 0
            min_kg = kg if min_kg is None else min(min_kg, kg)

        kg = min_kg or 0
        return kg > 0, kg, cabin
