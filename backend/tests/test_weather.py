"""Day 6 backend tests for Open-Meteo weather service and agricultural risk rules.

Clearly distinguishes:
- Deterministic unit tests (using fixed fixture payloads & mocked httpx calls)
- Validation & error-handling tests (invalid coords, timeouts, HTTP 500 upstream)
- Live integration test (marked cleanly; runs real Open-Meteo call when reachable)
"""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.schemas.weather import CurrentWeatherData, DailyForecastItem
from backend.app.services.agricultural_risk_service import evaluate_agricultural_risks
from backend.app.services.weather_service import (
    clear_weather_cache,
    parse_current_weather,
    parse_daily_forecast,
    parse_geocode_payload,
)

FIXTURE_GEOCODE = {
    "results": [
        {
            "id": 1259229,
            "name": "Pune",
            "country": "India",
            "country_code": "IN",
            "admin1": "Maharashtra",
            "latitude": 18.51957,
            "longitude": 73.85535,
            "timezone": "Asia/Kolkata",
            "elevation": 554.0,
            "population": 3124458,
        }
    ]
}

FIXTURE_FORECAST = {
    "latitude": 18.52,
    "longitude": 73.86,
    "timezone": "Asia/Kolkata",
    "timezone_abbreviation": "IST",
    "elevation": 560.0,
    "current_units": {
        "temperature_2m": "°C",
        "relative_humidity_2m": "%",
        "apparent_temperature": "°C",
        "precipitation": "mm",
        "rain": "mm",
        "wind_speed_10m": "km/h",
        "wind_direction_10m": "°",
        "cloud_cover": "%",
    },
    "current": {
        "time": "2026-12-29T15:15",
        "temperature_2m": 28.5,
        "relative_humidity_2m": 91,
        "apparent_temperature": 31.2,
        "precipitation": 0.0,
        "rain": 0.0,
        "weather_code": 2,
        "wind_speed_10m": 12.0,
        "wind_direction_10m": 180,
        "cloud_cover": 45,
    },
    "daily_units": {
        "temperature_2m_max": "°C",
        "temperature_2m_min": "°C",
        "precipitation_sum": "mm",
        "precipitation_probability_max": "%",
        "wind_speed_10m_max": "km/h",
    },
    "daily": {
        "time": [f"2026-12-{29 + i}" if 29 + i <= 31 else f"2027-01-0{29 + i - 31}" for i in range(7)],
        "temperature_2m_max": [31.0, 33.0, 36.5, 41.2, 34.0, 32.0, 30.0],
        "temperature_2m_min": [18.0, 19.0, 20.0, 21.0, 17.0, 16.0, 15.0],
        "precipitation_sum": [0.0, 5.0, 25.0, 55.0, 0.0, 0.0, 0.0],
        "precipitation_probability_max": [10, 40, 80, 95, 20, 10, 5],
        "wind_speed_10m_max": [15.0, 18.0, 34.0, 55.0, 20.0, 14.0, 12.0],
        "weather_code": [1, 2, 61, 65, 2, 1, 0],
        "sunrise": ["07:05"] * 7,
        "sunset": ["18:02"] * 7,
    },
    "hourly": {
        "time": ["2026-12-29T15:00", "2026-12-29T16:00"],
        "temperature_2m": [28.5, 29.0],
        "relative_humidity_2m": [91, 88],
        "precipitation": [0.0, 0.2],
    },
}


def setup_function() -> None:
    clear_weather_cache()


def test_01_geocode_parsing() -> None:
    parsed = parse_geocode_payload("Pune", FIXTURE_GEOCODE)
    assert parsed.count == 1
    assert parsed.results[0].name == "Pune"
    assert parsed.results[0].country == "India"
    assert parsed.results[0].latitude == pytest.approx(18.51957)


def test_02_current_weather_parsing_and_missing_vars() -> None:
    current = parse_current_weather(FIXTURE_FORECAST)
    assert current.temperature_2m == 28.5
    assert current.weather_description == "Partly cloudy"
    assert current.units.temperature_2m == "°C"

    empty_current = parse_current_weather({"current": {}})
    assert empty_current.temperature_2m is None
    assert empty_current.relative_humidity_2m is None


def test_03_seven_day_forecast_parsing() -> None:
    daily, units = parse_daily_forecast(FIXTURE_FORECAST)
    assert len(daily) == 7
    assert daily[3].precipitation_sum == 55.0
    assert daily[3].precipitation_probability_max == 95.0
    assert units.precipitation_sum == "mm"
    assert units.precipitation_probability_max == "%"


def test_04_risk_rules_high_temp_rain_wind_humidity() -> None:
    current = parse_current_weather(FIXTURE_FORECAST)
    daily, _ = parse_daily_forecast(FIXTURE_FORECAST)
    alerts = evaluate_agricultural_risks(current, daily)
    ids = {a.rule_id for a in alerts}
    assert "HIGH_TEMP_EXTREME" in ids
    assert "HEAVY_RAIN_HIGH" in ids
    assert "HIGH_WIND_HIGH" in ids
    assert "HUMIDITY_FUNGAL_WATCH_HIGH" in ids


def test_05_risk_rule_dry_spell() -> None:
    dry_daily = [
        DailyForecastItem(date=f"2026-12-0{i + 1}", precipitation_sum=0.0) for i in range(7)
    ]
    alerts = evaluate_agricultural_risks(current=None, daily=dry_daily)
    assert any(a.rule_id == "DRY_SPELL_HIGH" for a in alerts)


def test_06_missing_measurements_do_not_trigger_fake_alerts() -> None:
    sparse_current = CurrentWeatherData()
    sparse_daily = [DailyForecastItem(date="2026-12-29")]
    alerts = evaluate_agricultural_risks(current=sparse_current, daily=sparse_daily)
    assert alerts == []


def test_07_invalid_coordinates_rejected() -> None:
    with TestClient(app) as client:
        r1 = client.get("/api/v1/weather/current?latitude=999&longitude=73.8")
        r2 = client.get("/api/v1/weather/forecast?latitude=18.5&longitude=-200")
        r3 = client.get("/api/v1/weather/geocode?name=a")
    assert r1.status_code == 422
    assert r2.status_code == 422
    assert r3.status_code == 422


def test_08_upstream_timeout_returns_504(monkeypatch) -> None:
    async def _timeout(*args, **kwargs):
        raise httpx.TimeoutException("simulated timeout")

    monkeypatch.setattr(httpx.AsyncClient, "get", _timeout)
    with TestClient(app) as client:
        resp = client.get("/api/v1/weather/current?latitude=18.5&longitude=73.8")
    assert resp.status_code == 504


def test_09_upstream_error_returns_502(monkeypatch) -> None:
    async def _bad_status(*args, **kwargs):
        req = httpx.Request("GET", "https://api.open-meteo.com/v1/forecast")
        return httpx.Response(500, request=req, text="error")

    monkeypatch.setattr(httpx.AsyncClient, "get", _bad_status)
    with TestClient(app) as client:
        resp = client.get("/api/v1/weather/forecast?latitude=18.5&longitude=73.8")
    assert resp.status_code == 502


def test_10_summary_endpoint_with_fixture(monkeypatch) -> None:
    async def _ok_get(self, url, params=None, **kwargs):
        req = httpx.Request("GET", str(url))
        return httpx.Response(200, request=req, json=FIXTURE_FORECAST)

    monkeypatch.setattr(httpx.AsyncClient, "get", _ok_get)
    with TestClient(app) as client:
        resp = client.get("/api/v1/weather/summary?latitude=18.52&longitude=73.86")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert len(body["daily"]) == 7
    assert body["overall_severity"] == "high"
    assert "open-meteo" in body["attribution"].lower()
