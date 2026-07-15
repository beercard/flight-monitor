"""Pruebas de ScoringService."""

from __future__ import annotations

from app.services.scoring_service import (
    DEFAULT_AIRLINE_QUALITY,
    ScoringService,
    airline_quality,
)
from tests.conftest import make_offer


def test_airline_quality_known_and_unknown() -> None:
    assert airline_quality("ANA") == 95
    assert airline_quality("Aerolinea Desconocida XYZ") == DEFAULT_AIRLINE_QUALITY


def test_airline_quality_multiple_airlines_averages() -> None:
    # ANA (95) + LATAM (76) -> 86 (redondeado)
    assert airline_quality("ANA, LATAM") == round((95 + 76) / 2)


def test_scores_within_bounds() -> None:
    service = ScoringService()
    offers = [
        make_offer(price=1200.0, stops=0, duration_minutes=1500, airline="ANA"),
        make_offer(price=2500.0, stops=2, duration_minutes=2400, airline="China Eastern"),
    ]
    for _, score in service.score_offers(offers):
        assert 0.0 <= score <= 100.0


def test_better_offer_scores_higher() -> None:
    service = ScoringService()
    good = make_offer(price=1200.0, stops=0, duration_minutes=1500, airline="ANA")
    bad = make_offer(price=2500.0, stops=2, duration_minutes=2400, airline="China Eastern")
    scored = service.score_offers([good, bad])
    assert scored[0][0] is good
    assert scored[0][1] > scored[1][1]


def test_ranking_is_sorted_descending() -> None:
    service = ScoringService()
    offers = [
        make_offer(price=float(price), stops=stops)
        for price, stops in [(2000, 2), (1500, 1), (1200, 0), (1800, 1)]
    ]
    scores = [score for _, score in service.score_offers(offers)]
    assert scores == sorted(scores, reverse=True)


def test_empty_offers_returns_empty() -> None:
    assert ScoringService().score_offers([]) == []
