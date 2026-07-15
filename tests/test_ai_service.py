"""Pruebas del servicio de IA (sin llamadas reales a la API)."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.core.exceptions import AIServiceError
from app.schemas.flight import PriceAnalysis
from app.services.ai_service import AIService
from tests.conftest import make_offer


def test_disabled_without_api_key() -> None:
    service = AIService(get_settings().model_copy(update={"openai_api_key": ""}))
    assert not service.enabled
    with pytest.raises(AIServiceError):
        service.generate_daily_report([(make_offer(), 80.0)], {}, [])


def test_fails_without_offers() -> None:
    service = AIService(get_settings().model_copy(update={"openai_api_key": "test-key"}))
    with pytest.raises(AIServiceError):
        service.generate_daily_report([], {}, [])


def test_prompt_includes_offers_and_analysis() -> None:
    service = AIService(get_settings().model_copy(update={"openai_api_key": "test-key"}))
    offer = make_offer(price=1234.0, airline="ANA")
    analysis = PriceAnalysis(
        combination_key=offer.combination_key,
        current_price=1234.0,
        previous_price=1500.0,
        variation_abs=-266.0,
        variation_pct=-17.73,
        historical_min=1300.0,
        historical_max=2000.0,
        historical_avg=1700.0,
        is_new_historical_min=True,
        dropped_over_threshold=True,
        is_error_fare=False,
    )
    prompt = service._build_prompt(
        [(offer, 88.5)],
        {offer.combination_key: analysis},
        ["Bajo USD 266: EZE -> NRT"],
    )
    assert "EZE->NRT" in prompt
    assert "USD 1234" in prompt
    assert "score 88.5/100" in prompt
    assert "NUEVO MINIMO HISTORICO" in prompt
    assert "Bajo USD 266" in prompt


def test_extract_report_from_openai_payload() -> None:
    payload = {
        "choices": [
            {
                "message": {
                    "content": "## Resumen ejecutivo\nTodo bien."
                }
            }
        ],
        "usage": {"completion_tokens": 42},
    }
    assert AIService._extract_report(payload) == "## Resumen ejecutivo\nTodo bien."
