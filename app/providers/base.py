"""Interfaz comun que debe implementar todo proveedor de vuelos.

Para agregar una nueva fuente:
  1. Crear un modulo en app/providers/ con una clase que herede de BaseProvider.
  2. Implementar `name`, `is_configured` y `_search`.
  3. Registrarla en app/providers/registry.py.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import httpx
from loguru import logger

from app.core.config import Settings, get_settings
from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.schemas.flight import FlightOffer


class BaseProvider(ABC):
    """Contrato comun de todos los proveedores."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    @abstractmethod
    def name(self) -> str:
        """Identificador unico del proveedor (se persiste en la columna provider)."""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """True si el proveedor tiene credenciales y puede usarse."""

    @property
    def daily_request_limit(self) -> int:
        """Maximo de consultas por corrida diaria (0 = sin limite).

        Los proveedores con cuota mensual ajustada (p. ej. Amadeus free tier)
        lo sobreescriben; el orquestador rota las combinaciones consultadas
        cada dia para repartir la cobertura.
        """
        return 0

    @abstractmethod
    def _search(
        self,
        client: httpx.Client,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        """Consulta la fuente y devuelve ofertas normalizadas."""

    def search(
        self,
        origin: str,
        destination: str,
        departure_date: date,
        return_date: date,
    ) -> list[FlightOffer]:
        """Punto de entrada publico con manejo de errores homogeneo."""
        if not self.is_configured:
            raise ProviderNotConfiguredError(self.name)
        try:
            with httpx.Client(timeout=self.settings.provider_request_timeout) as client:
                offers = self._search(client, origin, destination, departure_date, return_date)
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderError(self.name, f"timeout: {exc}") from exc
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                self.name, f"HTTP {exc.response.status_code}: {exc.response.text[:200]}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(self.name, f"error de red: {exc}") from exc
        except (KeyError, ValueError, TypeError) as exc:
            raise ProviderError(self.name, f"respuesta inesperada: {exc}") from exc

        logger.debug(
            "{}: {} ofertas para {}->{} {}/{}",
            self.name, len(offers), origin, destination, departure_date, return_date,
        )
        return offers

    # ------------------------------------------------------------------
    # Utilidades compartidas de parseo
    # ------------------------------------------------------------------
    @staticmethod
    def _safe_int(value: object, default: int = 0) -> int:
        try:
            return int(float(str(value)))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _safe_float(value: object, default: float = 0.0) -> float:
        try:
            return float(str(value))
        except (TypeError, ValueError):
            return default
