from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.database.session import get_db
from backend.app.schemas.weather import (
    GeocodeResponse,
    WeatherCurrentResponse,
    WeatherForecastResponse,
    WeatherRisksResponse,
    WeatherSummaryResponse,
)
from backend.app.services.weather_service import (
    geocode_location,
    get_current_weather,
    get_weather_forecast,
    get_weather_risks,
    get_weather_summary,
)

router = APIRouter(prefix="/weather", tags=["Weather Intelligence"])


@router.get("/geocode", response_model=GeocodeResponse, summary="Search locations via Open-Meteo Geocoding")
async def search_locations(
    name: str = Query(..., min_length=2, max_length=100, description="City or town name to search."),
    count: int = Query(default=8, ge=1, le=20),
    settings: Settings = Depends(get_settings),
) -> GeocodeResponse:
    """Return real matching locations and coordinates from Open-Meteo Geocoding API."""
    return await geocode_location(name=name, count=count, settings=settings)


@router.get("/current", response_model=WeatherCurrentResponse, summary="Current weather observations")
async def weather_current(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    settings: Settings = Depends(get_settings),
) -> WeatherCurrentResponse:
    """Retrieve live current weather variables from Open-Meteo for validated coordinates."""
    return await get_current_weather(latitude=latitude, longitude=longitude, settings=settings)


@router.get("/forecast", response_model=WeatherForecastResponse, summary="7-day weather forecast")
async def weather_forecast(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    settings: Settings = Depends(get_settings),
) -> WeatherForecastResponse:
    """Retrieve 7-day daily forecast and 48-hour temperature/humidity trend points."""
    return await get_weather_forecast(latitude=latitude, longitude=longitude, settings=settings)


@router.get("/risks", response_model=WeatherRisksResponse, summary="Rule-based agricultural weather alerts")
async def weather_risks(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    crop: str | None = Query(default=None, max_length=60, description="Optional crop name for future rule overrides."),
    settings: Settings = Depends(get_settings),
) -> WeatherRisksResponse:
    """Evaluate preliminary transparent rule-based agricultural weather hazards."""
    return await get_weather_risks(latitude=latitude, longitude=longitude, crop=crop, settings=settings)


@router.get("/summary", response_model=WeatherSummaryResponse, summary="Combined current, 7-day forecast, and risk summary")
async def weather_summary(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    crop: str | None = Query(default=None, max_length=60),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> WeatherSummaryResponse:
    """Return combined real Open-Meteo weather summary and persist deduplicated hourly snapshot."""
    return await get_weather_summary(
        latitude=latitude,
        longitude=longitude,
        crop=crop,
        settings=settings,
        db=db,
    )
