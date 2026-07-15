"""Tabla flights: historico completo de resultados de busqueda (nunca se sobreescribe)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Index, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Flight(Base):
    __tablename__ = "flights"
    __table_args__ = (
        Index("ix_flights_combination", "origin", "destination", "departure_date", "return_date"),
        Index("ix_flights_search_date", "search_date"),
        Index("ix_flights_provider", "provider"),
        Index("ix_flights_price", "price"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    search_date: Mapped[date] = mapped_column(Date, nullable=False)
    origin: Mapped[str] = mapped_column(String(3), nullable=False)
    destination: Mapped[str] = mapped_column(String(3), nullable=False)
    departure_date: Mapped[date] = mapped_column(Date, nullable=False)
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    airline: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    stops: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    baggage: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    baggage_kg: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_layover_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    booking_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    fare_class: Mapped[str] = mapped_column(String(50), nullable=False, default="economy")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    @property
    def combination_key(self) -> str:
        return (
            f"{self.origin}-{self.destination}-"
            f"{self.departure_date.isoformat()}-{self.return_date.isoformat()}"
        )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Flight {self.provider} {self.origin}->{self.destination} "
            f"{self.departure_date} ${self.price}>"
        )
