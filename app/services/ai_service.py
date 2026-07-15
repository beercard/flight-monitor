"""Informe diario inteligente generado con Claude (Anthropic API)."""

from __future__ import annotations

import anthropic
from loguru import logger

from app.core.config import Settings, get_settings
from app.core.exceptions import AIServiceError
from app.schemas.flight import FlightOffer, PriceAnalysis

_SYSTEM_PROMPT = (
    "Sos un analista experto en tarifas aereas internacionales, especializado en "
    "rutas entre Sudamerica (EZE Buenos Aires, ASU Asuncion) y Japon (NRT/HND Tokio, "
    "KIX Osaka, NGO Nagoya, FUK Fukuoka, CTS Sapporo). Recibis los mejores vuelos "
    "encontrados hoy por un monitor automatico, con su score (0-100), su variacion "
    "contra el ultimo precio registrado y sus estadisticas historicas. Todos los "
    "precios estan en USD, son tarifas economy con equipaje despachado de al menos "
    "23 kg incluido y maximo 2 escalas.\n\n"
    "Redacta el informe en espanol rioplatense, claro y accionable, con EXACTAMENTE "
    "esta estructura en Markdown:\n"
    "## Resumen ejecutivo\n"
    "## Mejor compra\n"
    "## Mejor relacion precio/calidad\n"
    "## Ofertas destacadas\n"
    "## Comparacion con dias anteriores\n"
    "## Recomendacion\n"
    "En 'Recomendacion' elegi UNA de estas tres opciones y justificala: "
    "**Comprar ahora**, **Esperar** o **Seguir monitoreando**."
)


class AIService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: anthropic.Anthropic | None = None

    @property
    def enabled(self) -> bool:
        return self.settings.ai_enabled

    def _get_client(self) -> anthropic.Anthropic:
        if self._client is None:
            self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
        return self._client

    def generate_daily_report(
        self,
        scored_offers: list[tuple[FlightOffer, float]],
        analyses: dict[str, PriceAnalysis],
        alerts_summary: list[str],
    ) -> str:
        """Genera el informe diario. Lanza AIServiceError ante cualquier fallo."""
        if not self.enabled:
            raise AIServiceError("ANTHROPIC_API_KEY no esta configurada")
        if not scored_offers:
            raise AIServiceError("no hay ofertas para analizar")

        prompt = self._build_prompt(scored_offers, analyses, alerts_summary)
        try:
            response = self._get_client().messages.create(
                model=self.settings.ai_model,
                max_tokens=self.settings.ai_max_tokens,
                thinking={"type": "adaptive"},
                system=_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.RateLimitError as exc:
            raise AIServiceError(f"rate limit de Anthropic: {exc}") from exc
        except anthropic.APIStatusError as exc:
            raise AIServiceError(f"error de la API de Anthropic ({exc.status_code})") from exc
        except anthropic.APIConnectionError as exc:
            raise AIServiceError(f"error de conexion con Anthropic: {exc}") from exc

        if response.stop_reason == "refusal":
            raise AIServiceError("el modelo rechazo la solicitud")

        report = "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()
        if not report:
            raise AIServiceError("la respuesta del modelo llego vacia")

        logger.info(
            "Informe IA generado ({} tokens de salida)", response.usage.output_tokens
        )
        return report

    def _build_prompt(
        self,
        scored_offers: list[tuple[FlightOffer, float]],
        analyses: dict[str, PriceAnalysis],
        alerts_summary: list[str],
    ) -> str:
        limit = self.settings.ai_max_flights_in_report
        lines: list[str] = [
            f"Fecha del informe: hoy. Top {min(limit, len(scored_offers))} vuelos del dia:",
            "",
        ]
        for rank, (offer, score) in enumerate(scored_offers[:limit], start=1):
            analysis = analyses.get(offer.combination_key)
            hours = offer.duration_minutes // 60
            mins = offer.duration_minutes % 60
            lines.append(
                f"{rank}. {offer.origin}->{offer.destination} "
                f"salida {offer.departure_date:%d/%m/%Y} regreso {offer.return_date:%d/%m/%Y} | "
                f"USD {offer.price:.0f} | score {score:.1f}/100 | {offer.airline} | "
                f"{offer.stops} escalas | {hours}h{mins:02d} | via {offer.provider}"
            )
            if analysis:
                parts: list[str] = []
                if analysis.variation_abs is not None:
                    sign = "+" if analysis.variation_abs >= 0 else ""
                    parts.append(
                        f"variacion vs ultimo registro: {sign}{analysis.variation_abs:.0f} USD "
                        f"({sign}{analysis.variation_pct:.1f}%)"
                    )
                if analysis.historical_min is not None:
                    parts.append(
                        f"historico min/prom/max: {analysis.historical_min:.0f}/"
                        f"{analysis.historical_avg:.0f}/{analysis.historical_max:.0f} USD"
                    )
                if analysis.is_new_historical_min:
                    parts.append("NUEVO MINIMO HISTORICO")
                if analysis.is_error_fare:
                    parts.append("POSIBLE ERROR FARE")
                if parts:
                    lines.append("   " + " | ".join(parts))

        if alerts_summary:
            lines += ["", "Alertas disparadas hoy:"]
            lines += [f"- {a}" for a in alerts_summary]
        else:
            lines += ["", "Hoy no se dispararon alertas."]

        lines += [
            "",
            "Genera el informe diario siguiendo exactamente la estructura indicada.",
        ]
        return "\n".join(lines)
