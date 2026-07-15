"""Pruebas de la generacion de combinaciones de busqueda."""

from __future__ import annotations

from datetime import date

from app.core.config import get_settings
from app.services.search_service import generate_combinations


def test_generates_all_march_2027_combinations() -> None:
    settings = get_settings()
    combos = generate_combinations(settings)
    # 2 origenes x 6 destinos x 31 salidas x 6 estadias (20-25)
    assert len(combos) == 2 * 6 * 31 * 6


def test_all_departures_in_march_2027() -> None:
    combos = generate_combinations(get_settings())
    for _, _, departure, _ in combos:
        assert date(2027, 3, 1) <= departure <= date(2027, 3, 31)


def test_stay_between_20_and_25_days() -> None:
    combos = generate_combinations(get_settings())
    for _, _, departure, ret in combos:
        assert 20 <= (ret - departure).days <= 25


def test_origins_and_destinations() -> None:
    combos = generate_combinations(get_settings())
    assert {c[0] for c in combos} == {"EZE", "ASU"}
    assert {c[1] for c in combos} == {"NRT", "HND", "KIX", "NGO", "FUK", "CTS"}


def test_max_combinations_limit() -> None:
    settings = get_settings().model_copy(update={"max_combinations_per_run": 10})
    assert len(generate_combinations(settings)) == 10
