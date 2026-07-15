"""Estadisticas agregadas para el dashboard y el endpoint /stats."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.daily_best import DailyBest
from app.models.flight import Flight
from app.models.setting import Setting
from app.schemas.flight import DailyBestOut, StatsOut


class StatsService:
    def get_stats(self, db: Session) -> StatsOut:
        total_flights = db.execute(select(func.count(Flight.id))).scalar_one()
        total_searches = db.execute(
            select(func.count(func.distinct(Flight.search_date)))
        ).scalar_one()
        min_price = db.execute(select(func.min(Flight.price))).scalar_one_or_none()
        avg_price = db.execute(select(func.avg(Flight.price))).scalar_one_or_none()

        best_row = db.execute(
            select(DailyBest)
            .order_by(DailyBest.date.desc(), DailyBest.rank.asc())
            .limit(1)
        ).scalar_one_or_none()

        active_alerts = db.execute(
            select(func.count(Alert.id)).where(Alert.notified.is_(False))
        ).scalar_one()

        history_rows = db.execute(
            select(
                Flight.search_date,
                Flight.origin,
                Flight.destination,
                func.min(Flight.price).label("min_price"),
            )
            .group_by(Flight.search_date, Flight.origin, Flight.destination)
            .order_by(Flight.search_date.asc())
        ).all()
        price_history = [
            {
                "date": row.search_date.isoformat(),
                "route": f"{row.origin}-{row.destination}",
                "min_price": float(row.min_price),
            }
            for row in history_rows
        ]

        providers = [
            row for (row,) in db.execute(select(func.distinct(Flight.provider))).all()
        ]
        airlines = [
            row
            for (row,) in db.execute(
                select(func.distinct(Flight.airline)).order_by(Flight.airline)
            ).all()
            if row
        ]

        return StatsOut(
            total_flights=total_flights,
            total_searches=total_searches,
            min_price=float(min_price) if min_price is not None else None,
            avg_price=round(float(avg_price), 2) if avg_price is not None else None,
            best_offer=DailyBestOut.model_validate(best_row) if best_row else None,
            active_alerts=active_alerts,
            last_run=Setting.get(db, "last_run") or None,
            price_history=price_history,
            providers=sorted(providers),
            airlines=sorted(airlines),
        )
