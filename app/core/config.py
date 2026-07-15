"""Configuracion central de la aplicacion, cargada desde variables de entorno / .env."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Aplicacion ---
    app_name: str = "Flight Monitor"
    environment: str = "production"
    log_level: str = "INFO"
    secret_key: str = "change-me"

    # --- Base de datos ---
    database_url: str = "postgresql+psycopg2://flights:flights@db:5432/flights"

    # --- Scheduler ---
    scheduler_enabled: bool = True
    timezone: str = "America/Argentina/Buenos_Aires"
    schedule_hour: int = 9
    schedule_minute: int = 0

    # --- Parametros de busqueda ---
    search_origins: str = "EZE,ASU"
    search_destinations: str = "NRT,HND,KIX,NGO,FUK,CTS"
    search_year: int = 2027
    search_month: int = 3
    stay_min_days: int = 20
    stay_max_days: int = 25
    departure_step_days: int = 1
    stay_step_days: int = 1
    # 0 = sin limite. Util para no agotar cuotas de APIs (SerpAPI, RapidAPI...).
    max_combinations_per_run: int = 0
    provider_request_timeout: float = 30.0

    # --- Filtros ---
    cabin_class: str = "economy"
    min_baggage_kg: int = 23
    max_stops: int = 2
    max_layover_minutes: int = 480  # 8 horas
    layover_savings_threshold_usd: float = 250.0

    # --- Analisis / alertas ---
    price_drop_alert_usd: float = 100.0
    error_fare_ratio: float = 0.6

    # --- Scoring (pesos, deben sumar 1.0) ---
    score_weight_price: float = 0.45
    score_weight_duration: float = 0.20
    score_weight_stops: float = 0.20
    score_weight_airline: float = 0.15

    # --- Proveedores ---
    # Travelpayouts / Aviasales Data API: gratuita, sin cuota mensual.
    travelpayouts_token: str = ""
    # Amadeus Self-Service: ~2000 busquedas gratis/mes -> limite diario.
    amadeus_api_key: str = ""
    amadeus_api_secret: str = ""
    amadeus_env: str = "test"  # test | production
    amadeus_daily_limit: int = 66  # ~2000/mes repartidas por dia (0 = sin limite)
    serpapi_api_key: str = ""
    skyscanner_api_key: str = ""
    skyscanner_api_host: str = "sky-scanner3.p.rapidapi.com"
    kayak_api_key: str = ""
    kayak_api_host: str = "kayak-flights.p.rapidapi.com"
    tripcom_api_key: str = ""
    tripcom_api_host: str = "trip-com-flights.p.rapidapi.com"
    expedia_api_key: str = ""
    expedia_api_host: str = "expedia13.p.rapidapi.com"
    despegar_api_key: str = ""
    despegar_api_url: str = "https://api.despegar.com/v3"

    # --- IA (Claude / Anthropic) ---
    anthropic_api_key: str = ""
    ai_model: str = "claude-opus-4-8"
    ai_max_flights_in_report: int = 15
    ai_max_tokens: int = 4096

    # --- Notificaciones ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_to: str = ""
    smtp_use_tls: bool = True

    currency: str = Field(default="USD")

    @property
    def origins(self) -> list[str]:
        return [o.strip().upper() for o in self.search_origins.split(",") if o.strip()]

    @property
    def destinations(self) -> list[str]:
        return [d.strip().upper() for d in self.search_destinations.split(",") if d.strip()]

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_from and self.smtp_to)

    @property
    def ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
