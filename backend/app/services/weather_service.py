"""Asynchronous Open-Meteo weather client with TTL caching and snapshot deduplication.

Never fabricates weather values or coordinates. Handles upstream timeouts and HTTP
errors cleanly, returning structured HTTP 502 / 504 errors.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.weather_config import (
    OPEN_METEO_ATTRIBUTION,
    RULE_ENGINE_VERSION,
    describe_weather_code,
)
from backend.app.database.models import AgriculturalAlert, WeatherSnapshot
from backend.app.schemas.weather import (
    AgriculturalRiskAlert,
    CurrentWeatherData,
    CurrentWeatherUnits,
    DailyForecastItem,
    DailyForecastUnits,
    GeocodeLocation,
    GeocodeResponse,
    HourlyTrendPoint,
    WeatherCurrentResponse,
    WeatherForecastResponse,
    WeatherRisksResponse,
    WeatherSummaryResponse,
)
from backend.app.services.agricultural_risk_service import (
    compute_overall_severity,
    evaluate_agricultural_risks,
)

logger = logging.getLogger(__name__)

CURRENT_VARS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation,rain,weather_code,wind_speed_10m,wind_direction_10m,cloud_cover"
)
DAILY_VARS = (
    "temperature_2m_max,temperature_2m_min,precipitation_sum,"
    "precipitation_probability_max,wind_speed_10m_max,weather_code,sunrise,sunset"
)
HOURLY_VARS = "temperature_2m,relative_humidity_2m,precipitation"


class _TTLCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        if ttl_seconds > 0:
            self._store[key] = (time.monotonic() + ttl_seconds, value)

    def clear(self) -> None:
        self._store.clear()


_weather_cache = _TTLCache()


def clear_weather_cache() -> None:
    _weather_cache.clear()


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


async def _fetch_json(url: str, params: dict[str, Any], timeout_seconds: float) -> dict[str, Any]:
    """Perform an async GET against Open-Meteo with explicit timeout & error mapping."""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout_seconds)) as client:
            response = await client.get(url, params=params)
    except httpx.TimeoutException as exc:
        logger.warning("Open-Meteo timeout for %s", url)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Weather provider timed out. Please retry shortly.",
        ) from exc
    except httpx.RequestError as exc:
        logger.warning("Open-Meteo network error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach weather provider.",
        ) from exc

    if response.status_code >= 400:
        logger.warning("Open-Meteo returned HTTP %d", response.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Weather provider returned HTTP {response.status_code}.",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Weather provider returned invalid JSON.",
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unexpected response structure from weather provider.",
        )
    if payload.get("error"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(payload.get("reason") or "Weather provider reported an error."),
        )
    return payload


def parse_geocode_payload(query: str, payload: dict[str, Any]) -> GeocodeResponse:
    raw_results = payload.get("results") or []
    results: list[GeocodeLocation] = []
    for item in raw_results:
        lat = _safe_float(item.get("latitude"))
        lon = _safe_float(item.get("longitude"))
        name = item.get("name")
        if lat is None or lon is None or not name:
            continue
        results.append(
            GeocodeLocation(
                id=_safe_int(item.get("id")),
                name=str(name),
                country=item.get("country"),
                country_code=item.get("country_code"),
                admin1=item.get("admin1"),
                admin2=item.get("admin2"),
                latitude=lat,
                longitude=lon,
                timezone=item.get("timezone"),
                elevation=_safe_float(item.get("elevation")),
                population=_safe_int(item.get("population")),
            )
        )
    return GeocodeResponse(
        query=query,
        count=len(results),
        results=results,
        attribution=OPEN_METEO_ATTRIBUTION,
        retrieved_at=datetime.now(timezone.utc),
    )


def parse_current_weather(payload: dict[str, Any]) -> CurrentWeatherData:
    raw = payload.get("current") or {}
    units = payload.get("current_units") or {}
    code = _safe_int(raw.get("weather_code"))
    return CurrentWeatherData(
        time=raw.get("time"),
        temperature_2m=_safe_float(raw.get("temperature_2m")),
        relative_humidity_2m=_safe_float(raw.get("relative_humidity_2m")),
        apparent_temperature=_safe_float(raw.get("apparent_temperature")),
        precipitation=_safe_float(raw.get("precipitation")),
        rain=_safe_float(raw.get("rain")),
        weather_code=code,
        weather_description=describe_weather_code(code),
        wind_speed_10m=_safe_float(raw.get("wind_speed_10m")),
        wind_direction_10m=_safe_float(raw.get("wind_direction_10m")),
        cloud_cover=_safe_float(raw.get("cloud_cover")),
        units=CurrentWeatherUnits(
            temperature_2m=units.get("temperature_2m"),
            relative_humidity_2m=units.get("relative_humidity_2m"),
            apparent_temperature=units.get("apparent_temperature"),
            precipitation=units.get("precipitation"),
            rain=units.get("rain"),
            wind_speed_10m=units.get("wind_speed_10m"),
            wind_direction_10m=units.get("wind_direction_10m"),
            cloud_cover=units.get("cloud_cover"),
        ),
    )


def parse_daily_forecast(payload: dict[str, Any]) -> tuple[list[DailyForecastItem], DailyForecastUnits]:
    daily = payload.get("daily") or {}
    units = payload.get("daily_units") or {}
    dates = daily.get("time") or []

    def _at(key: str, idx: int) -> Any:
        arr = daily.get(key)
        if isinstance(arr, list) and idx < len(arr):
            return arr[idx]
        return None

    items: list[DailyForecastItem] = []
    for idx, date_str in enumerate(dates):
        code = _safe_int(_at("weather_code", idx))
        items.append(
            DailyForecastItem(
                date=str(date_str),
                temperature_2m_max=_safe_float(_at("temperature_2m_max", idx)),
                temperature_2m_min=_safe_float(_at("temperature_2m_min", idx)),
                precipitation_sum=_safe_float(_at("precipitation_sum", idx)),
                precipitation_probability_max=_safe_float(_at("precipitation_probability_max", idx)),
                wind_speed_10m_max=_safe_float(_at("wind_speed_10m_max", idx)),
                weather_code=code,
                weather_description=describe_weather_code(code),
                sunrise=_at("sunrise", idx),
                sunset=_at("sunset", idx),
            )
        )

    parsed_units = DailyForecastUnits(
        temperature_2m_max=units.get("temperature_2m_max"),
        temperature_2m_min=units.get("temperature_2m_min"),
        precipitation_sum=units.get("precipitation_sum"),
        precipitation_probability_max=units.get("precipitation_probability_max"),
        wind_speed_10m_max=units.get("wind_speed_10m_max"),
    )
    return items, parsed_units


def parse_hourly_trends(payload: dict[str, Any], max_points: int = 48) -> list[HourlyTrendPoint]:
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    rhs = hourly.get("relative_humidity_2m") or []
    precs = hourly.get("precipitation") or []

    points: list[HourlyTrendPoint] = []
    for idx, ts in enumerate(times[:max_points]):
        points.append(
            HourlyTrendPoint(
                time=str(ts),
                temperature_2m=_safe_float(temps[idx]) if idx < len(temps) else None,
                relative_humidity_2m=_safe_float(rhs[idx]) if idx < len(rhs) else None,
                precipitation=_safe_float(precs[idx]) if idx < len(precs) else None,
            )
        )
    return points


def _persist_snapshot_if_new(
    db: Session | None,
    latitude: float,
    longitude: float,
    timezone_str: str | None,
    current: CurrentWeatherData,
    alerts: list[AgriculturalRiskAlert],
    retention_days: int = 30,
) -> None:
    """Persist deduplicated hourly snapshot & linked alerts without duplicating on refresh."""
    if db is None:
        return
    try:
        lat_bucket = round(latitude, 2)
        lon_bucket = round(longitude, 2)
        observed_hour = (current.time or datetime.now(timezone.utc).isoformat())[:13]

        existing = db.execute(
            select(WeatherSnapshot).where(
                WeatherSnapshot.lat_bucket == lat_bucket,
                WeatherSnapshot.lon_bucket == lon_bucket,
                WeatherSnapshot.observed_hour == observed_hour,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return

        # Prune expired snapshots beyond retention policy
        cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, retention_days))
        db.execute(delete(WeatherSnapshot).where(WeatherSnapshot.retrieved_at < cutoff))

        snapshot = WeatherSnapshot(
            owner_id=None,  # Scoped on Day 7 when JWT authentication is added
            latitude=latitude,
            longitude=longitude,
            lat_bucket=lat_bucket,
            lon_bucket=lon_bucket,
            observed_hour=observed_hour,
            timezone=timezone_str,
            temperature_2m=current.temperature_2m,
            relative_humidity_2m=current.relative_humidity_2m,
            precipitation=current.precipitation,
            wind_speed_10m=current.wind_speed_10m,
            weather_code=current.weather_code,
            raw_payload_json=json.dumps(current.model_dump()),
        )
        db.add(snapshot)
        db.flush()

        for alert in alerts:
            db.add(
                AgriculturalAlert(
                    snapshot_id=snapshot.id,
                    owner_id=None,
                    latitude=latitude,
                    longitude=longitude,
                    rule_id=alert.rule_id,
                    rule_version=alert.rule_version,
                    category=alert.category,
                    severity=alert.severity,
                    period=alert.period,
                    measured_value=alert.measured_value,
                    measurement_unit=alert.measurement_unit,
                    explanation=alert.explanation,
                )
            )
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.warning("Weather snapshot persistence skipped: %s", exc)


async def geocode_location(
    name: str,
    count: int = 8,
    settings: Settings | None = None,
) -> GeocodeResponse:
    cfg = settings or get_settings()
    clean_query = name.strip()
    cache_key = f"geo:{clean_query.lower()}:{count}"
    cached = _weather_cache.get(cache_key)
    if cached is not None:
        return cached

    payload = await _fetch_json(
        cfg.weather_geocoding_url,
        params={"name": clean_query, "count": count, "language": "en", "format": "json"},
        timeout_seconds=cfg.weather_timeout_seconds,
    )
    parsed = parse_geocode_payload(clean_query, payload)
    _weather_cache.set(cache_key, parsed, cfg.weather_cache_ttl_seconds)
    return parsed


async def _fetch_weather_bundle(
    latitude: float,
    longitude: float,
    settings: Settings | None = None,
) -> tuple[dict[str, Any], datetime, bool]:
    cfg = settings or get_settings()
    cache_key = f"wx:{round(latitude, 3)}:{round(longitude, 3)}"
    cached = _weather_cache.get(cache_key)
    if cached is not None:
        payload, retrieved_at = cached
        return payload, retrieved_at, True

    payload = await _fetch_json(
        cfg.weather_api_url,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": CURRENT_VARS,
            "daily": DAILY_VARS,
            "hourly": HOURLY_VARS,
            "forecast_days": 7,
            "timezone": "auto",
        },
        timeout_seconds=cfg.weather_timeout_seconds,
    )
    retrieved_at = datetime.now(timezone.utc)
    _weather_cache.set(cache_key, (payload, retrieved_at), cfg.weather_cache_ttl_seconds)
    return payload, retrieved_at, False


async def get_current_weather(
    latitude: float,
    longitude: float,
    settings: Settings | None = None,
) -> WeatherCurrentResponse:
    payload, retrieved_at, is_cached = await _fetch_weather_bundle(latitude, longitude, settings)
    return WeatherCurrentResponse(
        latitude=float(payload.get("latitude", latitude)),
        longitude=float(payload.get("longitude", longitude)),
        timezone=payload.get("timezone"),
        timezone_abbreviation=payload.get("timezone_abbreviation"),
        elevation=_safe_float(payload.get("elevation")),
        current=parse_current_weather(payload),
        attribution=OPEN_METEO_ATTRIBUTION,
        retrieved_at=retrieved_at,
        cached=is_cached,
    )


async def get_weather_forecast(
    latitude: float,
    longitude: float,
    settings: Settings | None = None,
) -> WeatherForecastResponse:
    payload, retrieved_at, is_cached = await _fetch_weather_bundle(latitude, longitude, settings)
    daily, daily_units = parse_daily_forecast(payload)
    hourly = parse_hourly_trends(payload, max_points=48)
    return WeatherForecastResponse(
        latitude=float(payload.get("latitude", latitude)),
        longitude=float(payload.get("longitude", longitude)),
        timezone=payload.get("timezone"),
        timezone_abbreviation=payload.get("timezone_abbreviation"),
        forecast_days=len(daily),
        daily=daily,
        daily_units=daily_units,
        hourly_trends=hourly,
        attribution=OPEN_METEO_ATTRIBUTION,
        retrieved_at=retrieved_at,
        cached=is_cached,
    )


async def get_weather_risks(
    latitude: float,
    longitude: float,
    crop: str | None = None,
    settings: Settings | None = None,
) -> WeatherRisksResponse:
    payload, retrieved_at, _ = await _fetch_weather_bundle(latitude, longitude, settings)
    current = parse_current_weather(payload)
    daily, _ = parse_daily_forecast(payload)
    alerts = evaluate_agricultural_risks(current=current, daily=daily, crop_name=crop)
    return WeatherRisksResponse(
        latitude=float(payload.get("latitude", latitude)),
        longitude=float(payload.get("longitude", longitude)),
        timezone=payload.get("timezone"),
        rule_version=RULE_ENGINE_VERSION,
        overall_severity=compute_overall_severity(alerts),
        alerts=alerts,
        attribution=OPEN_METEO_ATTRIBUTION,
        retrieved_at=retrieved_at,
    )


async def get_weather_summary(
    latitude: float,
    longitude: float,
    crop: str | None = None,
    settings: Settings | None = None,
    db: Session | None = None,
) -> WeatherSummaryResponse:
    cfg = settings or get_settings()
    payload, retrieved_at, is_cached = await _fetch_weather_bundle(latitude, longitude, cfg)
    current = parse_current_weather(payload)
    daily, daily_units = parse_daily_forecast(payload)
    hourly = parse_hourly_trends(payload, max_points=48)
    alerts = evaluate_agricultural_risks(current=current, daily=daily, crop_name=crop)

    _persist_snapshot_if_new(
        db=db,
        latitude=float(payload.get("latitude", latitude)),
        longitude=float(payload.get("longitude", longitude)),
        timezone_str=payload.get("timezone"),
        current=current,
        alerts=alerts,
        retention_days=cfg.weather_snapshot_retention_days,
    )

    return WeatherSummaryResponse(
        latitude=float(payload.get("latitude", latitude)),
        longitude=float(payload.get("longitude", longitude)),
        timezone=payload.get("timezone"),
        timezone_abbreviation=payload.get("timezone_abbreviation"),
        current=current,
        daily=daily,
        daily_units=daily_units,
        hourly_trends=hourly,
        risks=alerts,
        overall_severity=compute_overall_severity(alerts),
        rule_version=RULE_ENGINE_VERSION,
        risk_disclaimer=(
            "Rule-based preliminary weather hazards — NOT a trained AI model and NOT proof of "
            "crop disease. Verify locally with agronomic advice."
        ),
        attribution=OPEN_METEO_ATTRIBUTION,
        retrieved_at=retrieved_at,
        cached=is_cached,
    )
