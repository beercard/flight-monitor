"""Pruebas de la capa de proveedores (parseo y registro)."""

from __future__ import annotations

from datetime import date

import pytest

from app.core.config import get_settings
from app.core.exceptions import ProviderNotConfiguredError
from app.providers.registry import ProviderRegistry
from app.providers.serpapi_google_flights import SerpApiGoogleFlightsProvider
from app.providers.skyscanner import SkyscannerProvider

DEP = date(2027, 3, 10)
RET = date(2027, 3, 31)


def test_registry_contains_all_providers() -> None:
    registry = ProviderRegistry()
    names = {p.name for p in registry.all}
    assert names == {
        "travelpayouts",
        "amadeus",
        "google_flights",
        "skyscanner",
        "kayak",
        "tripcom",
        "expedia",
        "despegar",
    }


def test_unconfigured_provider_raises() -> None:
    provider = SerpApiGoogleFlightsProvider(
        get_settings().model_copy(update={"serpapi_api_key": ""})
    )
    with pytest.raises(ProviderNotConfiguredError):
        provider.search("EZE", "NRT", DEP, RET)


def test_serpapi_parses_item() -> None:
    provider = SerpApiGoogleFlightsProvider()
    item = {
        "price": 1450,
        "total_duration": 1900,
        "flights": [
            {"airline": "LATAM"},
            {"airline": "Japan Airlines"},
        ],
        "layovers": [{"duration": 240}],
        "booking_token": "abc123",
    }
    offer = provider._parse_item(item, "EZE", "NRT", DEP, RET)
    assert offer is not None
    assert offer.price == 1450.0
    assert offer.stops == 1
    assert offer.duration_minutes == 1900
    assert offer.max_layover_minutes == 240
    assert "Japan Airlines" in offer.airline
    assert offer.baggage_included and offer.baggage_kg == 23
    assert "abc123" in offer.booking_url


def test_serpapi_skips_item_without_price() -> None:
    provider = SerpApiGoogleFlightsProvider()
    assert provider._parse_item({}, "EZE", "NRT", DEP, RET) is None


def test_skyscanner_parses_itinerary() -> None:
    provider = SkyscannerProvider()
    itinerary = {
        "price": {"raw": 1620.5},
        "farePolicy": {"hasCheckedBagIncluded": True},
        "legs": [
            {
                "stopCount": 1,
                "durationInMinutes": 1200,
                "carriers": {"marketing": [{"name": "Qatar Airways"}]},
                "segments": [
                    {"arrival": "2027-03-10T20:00:00", "departure": "2027-03-10T08:00:00"},
                    {"arrival": "2027-03-11T10:00:00", "departure": "2027-03-10T23:00:00"},
                ],
            },
            {"stopCount": 1, "durationInMinutes": 1100, "carriers": {"marketing": []}},
        ],
    }
    offer = provider._parse_itinerary(itinerary, "EZE", "NRT", DEP, RET)
    assert offer is not None
    assert offer.price == 1620.5
    assert offer.stops == 1
    assert offer.duration_minutes == 2300
    assert offer.baggage_included
    assert offer.max_layover_minutes == 180  # 20:00 -> 23:00


def test_skyscanner_layover_minutes_handles_bad_data() -> None:
    assert SkyscannerProvider._layover_minutes(None, "2027-03-10T08:00:00") == 0
    assert SkyscannerProvider._layover_minutes("invalido", "2027-03-10T08:00:00") == 0
