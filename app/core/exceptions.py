"""Excepciones de dominio de la aplicacion."""

from __future__ import annotations


class FlightMonitorError(Exception):
    """Error base de la aplicacion."""


class ProviderError(FlightMonitorError):
    """Fallo al consultar un proveedor de vuelos."""

    def __init__(self, provider: str, message: str) -> None:
        self.provider = provider
        super().__init__(f"[{provider}] {message}")


class ProviderNotConfiguredError(ProviderError):
    """El proveedor no tiene credenciales configuradas."""

    def __init__(self, provider: str) -> None:
        super().__init__(provider, "no esta configurado (falta API key)")


class NotificationError(FlightMonitorError):
    """Fallo al enviar una notificacion."""


class AIServiceError(FlightMonitorError):
    """Fallo en el servicio de analisis con IA."""


class SearchAlreadyRunningError(FlightMonitorError):
    """Ya hay una busqueda en ejecucion."""
