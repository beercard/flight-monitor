"""Registro central de proveedores."""

from __future__ import annotations

from functools import lru_cache

from loguru import logger

from app.core.config import Settings, get_settings
from app.providers.amadeus import AmadeusProvider
from app.providers.base import BaseProvider
from app.providers.despegar import DespegarProvider
from app.providers.expedia import ExpediaProvider
from app.providers.kayak import KayakProvider
from app.providers.serpapi_google_flights import SerpApiGoogleFlightsProvider
from app.providers.skyscanner import SkyscannerProvider
from app.providers.travelpayouts import TravelpayoutsProvider
from app.providers.tripcom import TripComProvider

_PROVIDER_CLASSES: list[type[BaseProvider]] = [
    TravelpayoutsProvider,
    AmadeusProvider,
    SerpApiGoogleFlightsProvider,
    SkyscannerProvider,
    KayakProvider,
    TripComProvider,
    ExpediaProvider,
    DespegarProvider,
]


class ProviderRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        settings = settings or get_settings()
        self._providers: list[BaseProvider] = [cls(settings) for cls in _PROVIDER_CLASSES]

    @property
    def all(self) -> list[BaseProvider]:
        return list(self._providers)

    @property
    def enabled(self) -> list[BaseProvider]:
        enabled = [p for p in self._providers if p.is_configured]
        if not enabled:
            logger.warning("Ningun proveedor esta configurado; la busqueda no devolvera datos")
        return enabled

    def get(self, name: str) -> BaseProvider | None:
        return next((p for p in self._providers if p.name == name), None)


@lru_cache
def get_registry() -> ProviderRegistry:
    return ProviderRegistry()
