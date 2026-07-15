"""Mapeo de codigos IATA de aerolineas a nombres (para scoring e informes)."""

from __future__ import annotations

AIRLINE_NAMES: dict[str, str] = {
    "NH": "ANA",
    "JL": "Japan Airlines",
    "SQ": "Singapore Airlines",
    "QR": "Qatar Airways",
    "EK": "Emirates",
    "CX": "Cathay Pacific",
    "TK": "Turkish Airlines",
    "AF": "Air France",
    "KL": "KLM",
    "LH": "Lufthansa",
    "BA": "British Airways",
    "IB": "Iberia",
    "AA": "American Airlines",
    "UA": "United Airlines",
    "DL": "Delta Air Lines",
    "LA": "LATAM",
    "JJ": "LATAM",
    "AR": "Aerolineas Argentinas",
    "AC": "Air Canada",
    "CM": "Copa Airlines",
    "AV": "Avianca",
    "ET": "Ethiopian Airlines",
    "CA": "Air China",
    "MU": "China Eastern",
    "CZ": "China Southern",
    "KE": "Korean Air",
    "OZ": "Asiana Airlines",
    "BR": "EVA Air",
    "CI": "China Airlines",
    "AM": "Aeromexico",
    "G3": "Gol",
    "AD": "Azul",
}


def airline_name(code_or_name: str) -> str:
    """Traduce un codigo IATA a nombre; si ya es un nombre, lo devuelve tal cual."""
    key = code_or_name.strip().upper()
    return AIRLINE_NAMES.get(key, code_or_name.strip())
