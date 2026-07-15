"""Analisis de precios contra el historico y deteccion de alertas."""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.alert import Alert, AlertType
from app.models.flight import Flight
from app.schemas.flight import FlightOffer, PriceAnalysis


class AnalysisService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def analyze(self, db: Session, offer: FlightOffer, search_date: date) -> PriceAnalysis:
        """Compara la oferta con el historico de su combinacion (excluye el run actual)."""
        history_filter = (
            (Flight.origin == offer.origin)
            & (Flight.destination == offer.destination)
            & (Flight.departure_date == offer.departure_date)
            & (Flight.return_date == offer.return_date)
            & (Flight.search_date < search_date)
        )

        stats = db.execute(
            select(
                func.min(Flight.price),
                func.max(Flight.price),
                func.avg(Flight.price),
            ).where(history_filter)
        ).one()
        hist_min = float(stats[0]) if stats[0] is not None else None
        hist_max = float(stats[1]) if stats[1] is not None else None
        hist_avg = float(stats[2]) if stats[2] is not None else None

        # Ultimo precio registrado (minimo del ultimo dia de busqueda previo).
        last_date = db.execute(
            select(func.max(Flight.search_date)).where(history_filter)
        ).scalar_one_or_none()
        previous_price: float | None = None
        if last_date is not None:
            previous_price = db.execute(
                select(func.min(Flight.price)).where(
                    history_filter & (Flight.search_date == last_date)
                )
            ).scalar_one_or_none()
            previous_price = float(previous_price) if previous_price is not None else None

        variation_abs: float | None = None
        variation_pct: float | None = None
        if previous_price is not None:
            variation_abs = round(offer.price - previous_price, 2)
            variation_pct = (
                round(variation_abs / previous_price * 100, 2) if previous_price else None
            )

        s = self.settings
        return PriceAnalysis(
            combination_key=offer.combination_key,
            current_price=offer.price,
            previous_price=previous_price,
            variation_abs=variation_abs,
            variation_pct=variation_pct,
            historical_min=hist_min,
            historical_max=hist_max,
            historical_avg=hist_avg,
            is_new_historical_min=hist_min is not None and offer.price < hist_min,
            dropped_over_threshold=(
                variation_abs is not None and variation_abs <= -s.price_drop_alert_usd
            ),
            is_error_fare=(
                hist_avg is not None and offer.price < hist_avg * s.error_fare_ratio
            ),
        )

    def build_alerts(
        self, db: Session, offer: FlightOffer, analysis: PriceAnalysis, flight_id: int
    ) -> list[Alert]:
        """Crea (sin commit) las alertas que correspondan segun el analisis."""
        alerts: list[Alert] = []
        route = f"{offer.origin} -> {offer.destination}"
        dates = f"{offer.departure_date:%d/%m/%Y} - {offer.return_date:%d/%m/%Y}"

        if analysis.dropped_over_threshold and analysis.previous_price is not None:
            alerts.append(
                self._alert(
                    AlertType.PRICE_DROP,
                    f"Bajo USD {abs(analysis.variation_abs or 0):.0f}: {route} ({dates}) "
                    f"ahora USD {offer.price:.0f} (antes USD {analysis.previous_price:.0f}) "
                    f"via {offer.provider}",
                    offer,
                    flight_id,
                    analysis.previous_price,
                )
            )
        if analysis.is_new_historical_min:
            alerts.append(
                self._alert(
                    AlertType.NEW_HISTORICAL_MIN,
                    f"Nuevo minimo historico: {route} ({dates}) USD {offer.price:.0f} "
                    f"(minimo previo USD {analysis.historical_min:.0f}) via {offer.provider}",
                    offer,
                    flight_id,
                    analysis.historical_min,
                )
            )
        if analysis.is_error_fare:
            alerts.append(
                self._alert(
                    AlertType.ERROR_FARE,
                    f"Posible ERROR FARE: {route} ({dates}) USD {offer.price:.0f} — "
                    f"{100 - offer.price / (analysis.historical_avg or 1) * 100:.0f}% por debajo "
                    f"del promedio historico (USD {analysis.historical_avg:.0f}) via {offer.provider}",
                    offer,
                    flight_id,
                    analysis.historical_avg,
                )
            )

        for alert in alerts:
            db.add(alert)
        return alerts

    @staticmethod
    def _alert(
        type_: AlertType,
        message: str,
        offer: FlightOffer,
        flight_id: int,
        previous_price: float | None,
    ) -> Alert:
        return Alert(
            type=type_,
            message=message,
            flight_id=flight_id,
            origin=offer.origin,
            destination=offer.destination,
            departure_date=offer.departure_date,
            return_date=offer.return_date,
            price=offer.price,
            previous_price=previous_price,
            notified=False,
        )
