"""Pruebas de FilterService."""

from __future__ import annotations

from app.services.filter_service import FilterService
from tests.conftest import make_offer


def test_rejects_non_economy() -> None:
    service = FilterService()
    assert not service.passes_hard_rules(make_offer(cabin="business"))


def test_rejects_missing_baggage() -> None:
    service = FilterService()
    assert not service.passes_hard_rules(make_offer(baggage_included=False, baggage_kg=0))


def test_rejects_baggage_under_23kg() -> None:
    service = FilterService()
    assert not service.passes_hard_rules(make_offer(baggage_kg=20))


def test_rejects_more_than_two_stops() -> None:
    service = FilterService()
    assert not service.passes_hard_rules(make_offer(stops=3))


def test_accepts_compliant_offer() -> None:
    service = FilterService()
    assert service.passes_hard_rules(make_offer())


def test_long_layover_rejected_without_savings() -> None:
    service = FilterService()
    short = make_offer(price=1500.0, max_layover_minutes=200)
    long_expensive = make_offer(price=1400.0, max_layover_minutes=600)  # ahorra solo 100
    result = service.apply([short, long_expensive])
    assert short in result
    assert long_expensive not in result


def test_long_layover_accepted_with_savings_over_250() -> None:
    service = FilterService()
    short = make_offer(price=1800.0, max_layover_minutes=200)
    long_cheap = make_offer(price=1500.0, max_layover_minutes=600)  # ahorra 300
    result = service.apply([short, long_cheap])
    assert short in result
    assert long_cheap in result


def test_long_layover_accepted_when_no_short_alternative() -> None:
    service = FilterService()
    only_long = make_offer(price=1500.0, max_layover_minutes=600)
    assert service.apply([only_long]) == [only_long]
