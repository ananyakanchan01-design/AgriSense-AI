"""Configurable thresholds and WMO code mappings for AgriSense AI Weather Intelligence.

All agricultural risk thresholds here are PRELIMINARY general guidelines —
NOT universal crop-specific agronomic thresholds and NOT a trained ML model.
Future crop-specific rule sets can override fields via `RiskThresholds`.
"""

from __future__ import annotations

from dataclasses import dataclass

RULE_ENGINE_VERSION = "weather_rules_v1"
OPEN_METEO_ATTRIBUTION = "Weather data by Open-Meteo (https://open-meteo.com/)"


@dataclass(frozen=True)
class RiskThresholds:
    """Preliminary configurable thresholds for general agricultural weather alerts."""

    # 1. High-temperature stress (°C, daily max or current)
    high_temp_moderate_c: float = 35.0
    high_temp_high_c: float = 40.0

    # 2. Low-temperature / cold stress (°C, daily min or current)
    low_temp_moderate_c: float = 10.0
    low_temp_high_c: float = 4.0

    # 3. Heavy rainfall (mm/day precipitation sum)
    heavy_rain_moderate_mm: float = 20.0
    heavy_rain_high_mm: float = 50.0

    # 4. Dry-spell / low-rainfall window (total mm over 7-day forecast)
    dry_spell_days: int = 7
    dry_spell_moderate_total_mm: float = 5.0
    dry_spell_high_total_mm: float = 1.0

    # 5. High wind speed (km/h, max daily or current)
    high_wind_moderate_kmh: float = 30.0
    high_wind_high_kmh: float = 50.0

    # 6. High relative humidity favorable to certain fungal diseases (%)
    high_humidity_moderate_pct: float = 80.0
    high_humidity_high_pct: float = 90.0
    high_humidity_warm_min_c: float = 15.0
    high_humidity_warm_max_c: float = 32.0


DEFAULT_RISK_THRESHOLDS = RiskThresholds()

# Optional future crop-specific override registry (empty until domain-reviewed)
CROP_RISK_OVERRIDES: dict[str, RiskThresholds] = {}


def get_risk_thresholds(crop_name: str | None = None) -> RiskThresholds:
    if crop_name:
        key = crop_name.strip().lower()
        if key in CROP_RISK_OVERRIDES:
            return CROP_RISK_OVERRIDES[key]
    return DEFAULT_RISK_THRESHOLDS


# Official WMO Weather interpretation codes used by Open-Meteo
WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def describe_weather_code(code: int | None) -> str | None:
    if code is None:
        return None
    return WMO_WEATHER_CODES.get(int(code), f"Weather code {code}")
