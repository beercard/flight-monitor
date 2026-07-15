"""Filtros de negocio sobre las ofertas devueltas por los proveedores.

Reglas:
  - Solo cabina economy.
  - Equipaje despachado incluido, minimo 23 kg.
  - Maximo 2 escalas.
  - Escalas mayores a 8 horas solo se admiten si la oferta ahorra mas de
    USD 250 respecto de la mejor oferta que si cumple la regla de escalas.
"""

from __future__ import annotations

from loguru import logger

from app.core.config import Settings, get_settings
from app.schemas.flight import FlightOffer


class FilterService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def passes_hard_rules(self, offer: FlightOffer) -> bool:
        """Reglas duras: cabina, equipaje y escalas."""
        s = self.settings
        if offer.cabin.lower() != s.cabin_class.lower():
            return False
        if not offer.baggage_included or offer.baggage_kg < s.min_baggage_kg:
            return False
        if offer.stops > s.max_stops:
            return False
        return True

    def apply(self, offers: list[FlightOffer]) -> list[FlightOffer]:
        """Aplica reglas duras y luego la regla de escalas largas."""
        compliant = [o for o in offers if self.passes_hard_rules(o)]
        rejected = len(offers) - len(compliant)
        if rejected:
            logger.debug("Filtros duros descartaron {} de {} ofertas", rejected, len(offers))
        return self._apply_layover_rule(compliant)

    def _apply_layover_rule(self, offers: list[FlightOffer]) -> list[FlightOffer]:
        """Descarta escalas > max_layover salvo ahorro > umbral, por combinacion."""
        s = self.settings
        by_combination: dict[str, list[FlightOffer]] = {}
        for offer in offers:
            by_combination.setdefault(offer.combination_key, []).append(offer)

        result: list[FlightOffer] = []
        for combo_offers in by_combination.values():
            short_layover = [
                o for o in combo_offers if o.max_layover_minutes <= s.max_layover_minutes
            ]
            baseline = min((o.price for o in short_layover), default=None)
            for offer in combo_offers:
                if offer.max_layover_minutes <= s.max_layover_minutes:
                    result.append(offer)
                    continue
                # Escala larga: se admite solo si el ahorro supera el umbral.
                if baseline is None or (baseline - offer.price) > s.layover_savings_threshold_usd:
                    result.append(offer)
                else:
                    logger.debug(
                        "Descartada por escala larga sin ahorro suficiente: {} {} USD {}",
                        offer.provider, offer.combination_key, offer.price,
                    )
        return result
