"""Orquestador de la busqueda diaria.

Flujo completo:
  1. Genera todas las combinaciones origen x destino x fechas de marzo 2027
     con estadias de 20 a 25 dias.
  2. Consulta todos los proveedores habilitados.
  3. Aplica los filtros de negocio.
  4. Persiste el historico completo (nunca sobreescribe).
  5. Analiza precios contra el historico y genera alertas.
  6. Calcula el scoring, arma el ranking y guarda daily_best.
  7. Genera el informe con Claude y lo envia por Telegram/email.
"""

from __future__ import annotations

import random
import threading
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from loguru import logger
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    AIServiceError,
    ProviderError,
    SearchAlreadyRunningError,
)
from app.models.daily_best import DailyBest
from app.models.flight import Flight
from app.models.setting import Setting
from app.providers.registry import ProviderRegistry, get_registry
from app.schemas.flight import FlightOffer, PriceAnalysis, SearchRunResult
from app.services.ai_service import AIService
from app.services.analysis_service import AnalysisService
from app.services.filter_service import FilterService
from app.services.notification_service import NotificationService
from app.services.scoring_service import ScoringService

_run_lock = threading.Lock()


def generate_combinations(settings: Settings) -> list[tuple[str, str, date, date]]:
    """(origen, destino, salida, regreso) para todo el mes objetivo."""
    year, month = settings.search_year, settings.search_month
    first_day = date(year, month, 1)
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    days_in_month = (next_month - first_day).days

    combos: list[tuple[str, str, date, date]] = []
    for origin in settings.origins:
        for destination in settings.destinations:
            for day_offset in range(0, days_in_month, settings.departure_step_days):
                departure = first_day + timedelta(days=day_offset)
                for stay in range(
                    settings.stay_min_days,
                    settings.stay_max_days + 1,
                    settings.stay_step_days,
                ):
                    combos.append((origin, destination, departure, departure + timedelta(days=stay)))

    if settings.max_combinations_per_run > 0:
        combos = combos[: settings.max_combinations_per_run]
    return combos


class SearchService:
    def __init__(
        self,
        settings: Settings | None = None,
        registry: ProviderRegistry | None = None,
        filter_service: FilterService | None = None,
        analysis_service: AnalysisService | None = None,
        scoring_service: ScoringService | None = None,
        ai_service: AIService | None = None,
        notification_service: NotificationService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.registry = registry or get_registry()
        self.filters = filter_service or FilterService(self.settings)
        self.analysis = analysis_service or AnalysisService(self.settings)
        self.scoring = scoring_service or ScoringService(self.settings)
        self.ai = ai_service or AIService(self.settings)
        self.notifications = notification_service or NotificationService(self.settings)

    # ------------------------------------------------------------------
    def run_daily_search(self, db: Session) -> SearchRunResult:
        if not _run_lock.acquire(blocking=False):
            raise SearchAlreadyRunningError("ya hay una busqueda en ejecucion")
        try:
            return self._run(db)
        finally:
            _run_lock.release()

    def _run(self, db: Session) -> SearchRunResult:
        tz = ZoneInfo(self.settings.timezone)
        search_date = datetime.now(tz).date()
        combos = generate_combinations(self.settings)
        providers = self.registry.enabled
        logger.info(
            "Iniciando busqueda diaria: {} combinaciones x {} proveedores",
            len(combos), len(providers),
        )

        raw_offers = self._collect_offers(providers, combos)
        offers = self.filters.apply(raw_offers)
        logger.info("{} ofertas crudas -> {} tras filtros", len(raw_offers), len(offers))

        analyses: dict[str, PriceAnalysis] = {}
        alerted_keys: set[str] = set()
        alert_messages: list[str] = []
        saved = 0
        alerts_created = 0

        for offer in offers:
            key = offer.combination_key
            # El analisis se hace por combinacion, con el mejor precio del dia.
            if key not in analyses:
                analyses[key] = self.analysis.analyze(
                    db, self._best_of(offers, key), search_date
                )
            flight = self._persist_offer(db, offer, search_date)
            saved += 1

            analysis = analyses[key]
            # Las alertas se disparan una sola vez por combinacion, sobre la
            # oferta mas barata del dia (la que se uso para el analisis).
            if key not in alerted_keys and offer.price == analysis.current_price:
                alerted_keys.add(key)
                new_alerts = self.analysis.build_alerts(db, offer, analysis, flight.id)
                alerts_created += len(new_alerts)
                alert_messages.extend(a.message for a in new_alerts)
        db.commit()

        scored = self.scoring.score_offers(offers)
        self._persist_daily_best(db, scored, search_date)
        Setting.set(db, "last_run", datetime.now(tz).isoformat(timespec="seconds"))
        db.commit()

        # Alertas inmediatas.
        if alert_messages:
            self.notifications.send_alert("\n\n".join(alert_messages))

        # Informe IA + envio diario.
        if scored and self.ai.enabled:
            try:
                report = self.ai.generate_daily_report(scored, analyses, alert_messages)
                Setting.set(db, "last_ai_report", report)
                Setting.set(db, "last_ai_report_date", search_date.isoformat())
                db.commit()
                self.notifications.send_daily_report(report)
            except AIServiceError as exc:
                logger.error("No se pudo generar el informe IA: {}", exc)
        elif scored:
            logger.warning("IA deshabilitada (falta ANTHROPIC_API_KEY); se omite el informe")

        result = SearchRunResult(
            status="ok",
            message=f"Busqueda completada: {saved} ofertas guardadas",
            combinations_searched=len(combos),
            offers_found=len(raw_offers),
            offers_saved=saved,
            alerts_created=alerts_created,
        )
        logger.info("Busqueda diaria finalizada: {}", result.message)
        return result

    # ------------------------------------------------------------------
    def _collect_offers(
        self, providers: list, combos: list[tuple[str, str, date, date]]
    ) -> list[FlightOffer]:
        offers: list[FlightOffer] = []
        for provider in providers:
            provider_combos = self._combos_for_provider(provider, combos)
            if len(provider_combos) < len(combos):
                logger.info(
                    "{}: limite diario de {} consultas; hoy consulta {} de {} combinaciones",
                    provider.name, provider.daily_request_limit,
                    len(provider_combos), len(combos),
                )
            failures = 0
            for origin, destination, departure, ret in provider_combos:
                try:
                    offers.extend(provider.search(origin, destination, departure, ret))
                except ProviderError as exc:
                    failures += 1
                    logger.warning("Proveedor con error (continua): {}", exc)
                    if failures >= 5:
                        logger.error(
                            "{}: demasiados errores consecutivos, se omite el resto del run",
                            provider.name,
                        )
                        break
        return offers

    @staticmethod
    def _combos_for_provider(
        provider, combos: list[tuple[str, str, date, date]]
    ) -> list[tuple[str, str, date, date]]:
        """Aplica el limite diario del proveedor rotando la seleccion.

        La muestra se sortea con una semilla basada en la fecha, de modo que
        cada dia se consulta un subconjunto distinto y con el correr de los
        dias se cubre todo el espacio de combinaciones.
        """
        limit = getattr(provider, "daily_request_limit", 0) or 0
        if limit <= 0 or limit >= len(combos):
            return combos
        seed = date.today().toordinal() * 31 + hash(provider.name) % 1000
        return random.Random(seed).sample(combos, limit)

    @staticmethod
    def _best_of(offers: list[FlightOffer], combination_key: str) -> FlightOffer:
        candidates = [o for o in offers if o.combination_key == combination_key]
        return min(candidates, key=lambda o: o.price)

    @staticmethod
    def _persist_offer(db: Session, offer: FlightOffer, search_date: date) -> Flight:
        flight = Flight(
            provider=offer.provider,
            search_date=search_date,
            origin=offer.origin,
            destination=offer.destination,
            departure_date=offer.departure_date,
            return_date=offer.return_date,
            price=offer.price,
            currency=offer.currency,
            airline=offer.airline,
            stops=offer.stops,
            duration_minutes=offer.duration_minutes,
            baggage=offer.baggage_label,
            baggage_kg=offer.baggage_kg,
            max_layover_minutes=offer.max_layover_minutes,
            booking_url=offer.booking_url,
            fare_class=offer.fare_class,
        )
        db.add(flight)
        db.flush()  # asigna id sin cerrar la transaccion
        return flight

    def _persist_daily_best(
        self,
        db: Session,
        scored: list[tuple[FlightOffer, float]],
        search_date: date,
        top_n: int = 20,
    ) -> None:
        # El historico nunca se sobreescribe: si se corre dos veces el mismo
        # dia, el ranking previo de ese dia se reemplaza pero flights queda intacto.
        db.query(DailyBest).filter(DailyBest.date == search_date).delete()
        for rank, (offer, score) in enumerate(scored[:top_n], start=1):
            flight = (
                db.query(Flight)
                .filter(
                    Flight.search_date == search_date,
                    Flight.provider == offer.provider,
                    Flight.origin == offer.origin,
                    Flight.destination == offer.destination,
                    Flight.departure_date == offer.departure_date,
                    Flight.return_date == offer.return_date,
                    Flight.price == offer.price,
                )
                .order_by(Flight.id.desc())
                .first()
            )
            if flight is None:
                continue
            db.add(
                DailyBest(
                    date=search_date,
                    flight_id=flight.id,
                    origin=offer.origin,
                    destination=offer.destination,
                    departure_date=offer.departure_date,
                    return_date=offer.return_date,
                    price=offer.price,
                    score=score,
                    rank=rank,
                )
            )
