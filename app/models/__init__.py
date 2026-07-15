"""Modelos ORM."""

from app.models.alert import Alert
from app.models.daily_best import DailyBest
from app.models.flight import Flight
from app.models.setting import Setting

__all__ = ["Alert", "DailyBest", "Flight", "Setting"]
