"""Capa de proveedores de datos de vuelos."""

from app.providers.base import BaseProvider
from app.providers.registry import ProviderRegistry, get_registry

__all__ = ["BaseProvider", "ProviderRegistry", "get_registry"]
