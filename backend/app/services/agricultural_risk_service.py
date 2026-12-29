"""Transparent, configurable rule-based agricultural weather risk engine.

IMPORTANT:
- This module is NOT a trained AI/ML model.
- Initial thresholds are preliminary general guidelines (configurable in `weather_config.py`).
- Alerts are skipped cleanly when required weather measurements are missing (`None`).
- High humidity alerts indicate weather conditions that *may* favor certain fungal diseases;
  they do NOT diagnose or prove fungal infection.
"""

from __future__ import annotations

from backend.app.core.weather_config import (
    RULE_ENGINE_VERSION,
    RiskThresholds,
    get_risk_thresholds,
)
from backend.app.schemas.weather import (
    AgriculturalRiskAlert,
    CurrentWeatherData,
    DailyForecastItem,
    RiskSeverity,
)

SEVERITY_RANK: dict[RiskSeverity, int] = {"low": 0, "moderate": 1, "high": 2}


def compute_overall_severity(alerts: list[AgriculturalRiskAlert]) -> RiskSeverity:
    if not alerts:
        return "low"
    return max((a.severity for a in alerts), key=lambda s: SEVERITY_RANK[s])


def evaluate_agricultural_risks(
    current: CurrentWeatherData | None,
    daily: list[DailyForecastItem],
    thresholds: RiskThresholds | None = None,
    crop_name: str | None = None,
) -> list[AgriculturalRiskAlert]:
    """Evaluate all 6 agricultural weather risk categories from real weather data."""
    cfg = thresholds or get_risk_thresholds(crop_name)
    alerts: list[AgriculturalRiskAlert] = []

    # 1. High-temperature stress (check daily max forecast)
    max_temps = [(d.date, d.temperature_2m_max) for d in daily if d.temperature_2m_max is not None]
    if max_temps:
        peak_date, peak_temp = max(max_temps, key=lambda x: x[1])
        if peak_temp >= cfg.high_temp_high_c:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HIGH_TEMP_EXTREME",
                    rule_version=RULE_ENGINE_VERSION,
                    category="High Temperature",
                    severity="high",
                    period=peak_date,
                    measurement_name="temperature_2m_max",
                    measured_value=round(peak_temp, 1),
                    measurement_unit="°C",
                    threshold_description=f">= {cfg.high_temp_high_c:.1f} °C (preliminary high threshold)",
                    explanation=f"Forecast daily maximum reaches {peak_temp:.1f} °C on {peak_date}, creating severe heat-stress risk for many crops.",
                    precaution="Consider early-morning or evening irrigation, mulching to conserve soil moisture, and avoiding daytime foliar spraying.",
                )
            )
        elif peak_temp >= cfg.high_temp_moderate_c:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HIGH_TEMP_MODERATE",
                    rule_version=RULE_ENGINE_VERSION,
                    category="High Temperature",
                    severity="moderate",
                    period=peak_date,
                    measurement_name="temperature_2m_max",
                    measured_value=round(peak_temp, 1),
                    measurement_unit="°C",
                    threshold_description=f">= {cfg.high_temp_moderate_c:.1f} °C (preliminary moderate threshold)",
                    explanation=f"Forecast daily maximum reaches {peak_temp:.1f} °C on {peak_date}, which may elevate evapotranspiration and water demand.",
                    precaution="Monitor soil moisture closely and consider timely irrigation for heat-sensitive crops.",
                )
            )

    # 2. Low-temperature / cold stress (check daily min forecast)
    min_temps = [(d.date, d.temperature_2m_min) for d in daily if d.temperature_2m_min is not None]
    if min_temps:
        low_date, low_temp = min(min_temps, key=lambda x: x[1])
        if low_temp <= cfg.low_temp_high_c:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="LOW_TEMP_FROST_WATCH",
                    rule_version=RULE_ENGINE_VERSION,
                    category="Low Temperature",
                    severity="high",
                    period=low_date,
                    measurement_name="temperature_2m_min",
                    measured_value=round(low_temp, 1),
                    measurement_unit="°C",
                    threshold_description=f"<= {cfg.low_temp_high_c:.1f} °C (preliminary high threshold)",
                    explanation=f"Forecast daily minimum drops to {low_temp:.1f} °C on {low_date}, risking chilling or frost injury for tender crops.",
                    precaution="Consider protective covers for seedlings/sensitive crops and monitor local frost advisories.",
                )
            )
        elif low_temp <= cfg.low_temp_moderate_c:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="LOW_TEMP_MODERATE",
                    rule_version=RULE_ENGINE_VERSION,
                    category="Low Temperature",
                    severity="moderate",
                    period=low_date,
                    measurement_name="temperature_2m_min",
                    measured_value=round(low_temp, 1),
                    measurement_unit="°C",
                    threshold_description=f"<= {cfg.low_temp_moderate_c:.1f} °C (preliminary moderate threshold)",
                    explanation=f"Forecast daily minimum drops to {low_temp:.1f} °C on {low_date}, which can slow germination or growth in warm-season crops.",
                    precaution="Check crop-specific cold tolerance and avoid over-watering poorly drained beds during cool nights.",
                )
            )

    # 3. Heavy rainfall (uses actual precipitation_sum, NOT probability)
    rain_days = [(d.date, d.precipitation_sum) for d in daily if d.precipitation_sum is not None]
    if rain_days:
        wet_date, wet_mm = max(rain_days, key=lambda x: x[1])
        if wet_mm >= cfg.heavy_rain_high_mm:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HEAVY_RAIN_HIGH",
                    rule_version=RULE_ENGINE_VERSION,
                    category="Heavy Rainfall",
                    severity="high",
                    period=wet_date,
                    measurement_name="precipitation_sum",
                    measured_value=round(wet_mm, 1),
                    measurement_unit="mm/day",
                    threshold_description=f">= {cfg.heavy_rain_high_mm:.1f} mm/day (preliminary high threshold)",
                    explanation=f"Forecast rainfall totals {wet_mm:.1f} mm on {wet_date}, raising waterlogging, runoff, and nutrient-leaching risk.",
                    precaution="Verify field drainage channels, postpone fertilizer/pesticide application before heavy rain, and monitor low-lying plots.",
                )
            )
        elif wet_mm >= cfg.heavy_rain_moderate_mm:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HEAVY_RAIN_MODERATE",
                    rule_version=RULE_ENGINE_VERSION,
                    category="Heavy Rainfall",
                    severity="moderate",
                    period=wet_date,
                    measurement_name="precipitation_sum",
                    measured_value=round(wet_mm, 1),
                    measurement_unit="mm/day",
                    threshold_description=f">= {cfg.heavy_rain_moderate_mm:.1f} mm/day (preliminary moderate threshold)",
                    explanation=f"Forecast rainfall totals {wet_mm:.1f} mm on {wet_date}, which may saturate soils or wash away recent foliar treatments.",
                    precaution="Ensure clear drainage pathways and schedule spraying or harvesting around rain windows.",
                )
            )

    # 4. Dry-spell / low-rainfall window (only evaluate when full window measurements exist)
    window = daily[: cfg.dry_spell_days]
    if len(window) >= cfg.dry_spell_days and all(d.precipitation_sum is not None for d in window):
        total_rain = sum(float(d.precipitation_sum or 0.0) for d in window)
        period_label = f"{window[0].date} to {window[-1].date}"
        if total_rain <= cfg.dry_spell_high_total_mm:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="DRY_SPELL_HIGH",
                    rule_version=RULE_ENGINE_VERSION,
                    category="Dry Spell",
                    severity="moderate",
                    period=period_label,
                    measurement_name="precipitation_sum_7d",
                    measured_value=round(total_rain, 1),
                    measurement_unit="mm / 7d",
                    threshold_description=f"<= {cfg.dry_spell_high_total_mm:.1f} mm over {cfg.dry_spell_days} days (preliminary threshold)",
                    explanation=f"Cumulative forecast precipitation is only {total_rain:.1f} mm across {cfg.dry_spell_days} days ({period_label}).",
                    precaution="Plan supplemental irrigation based on actual soil moisture and crop growth stage; consider mulching to reduce evaporation.",
                )
            )
        elif total_rain <= cfg.dry_spell_moderate_total_mm:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="DRY_SPELL_LOW",
                    rule_version=RULE_ENGINE_VERSION,
                    category="Dry Spell",
                    severity="low",
                    period=period_label,
                    measurement_name="precipitation_sum_7d",
                    measured_value=round(total_rain, 1),
                    measurement_unit="mm / 7d",
                    threshold_description=f"<= {cfg.dry_spell_moderate_total_mm:.1f} mm over {cfg.dry_spell_days} days (preliminary threshold)",
                    explanation=f"Light cumulative forecast rainfall ({total_rain:.1f} mm over {cfg.dry_spell_days} days). Rainfall alone may not meet high water demand.",
                    precaution="Track soil moisture if crops are in flowering or grain-fill stages.",
                )
            )

    # 5. High wind speed
    wind_days = [(d.date, d.wind_speed_10m_max) for d in daily if d.wind_speed_10m_max is not None]
    if wind_days:
        wind_date, max_wind = max(wind_days, key=lambda x: x[1])
        if max_wind >= cfg.high_wind_high_kmh:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HIGH_WIND_HIGH",
                    rule_version=RULE_ENGINE_VERSION,
                    category="High Wind",
                    severity="high",
                    period=wind_date,
                    measurement_name="wind_speed_10m_max",
                    measured_value=round(max_wind, 1),
                    measurement_unit="km/h",
                    threshold_description=f">= {cfg.high_wind_high_kmh:.1f} km/h (preliminary high threshold)",
                    explanation=f"Maximum daily wind speed forecast reaches {max_wind:.1f} km/h on {wind_date}, creating lodging and physical damage risk.",
                    precaution="Avoid chemical spraying due to drift risk, secure lightweight greenhouse/mulch covers, and inspect tall or staked crops.",
                )
            )
        elif max_wind >= cfg.high_wind_moderate_kmh:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HIGH_WIND_MODERATE",
                    rule_version=RULE_ENGINE_VERSION,
                    category="High Wind",
                    severity="moderate",
                    period=wind_date,
                    measurement_name="wind_speed_10m_max",
                    measured_value=round(max_wind, 1),
                    measurement_unit="km/h",
                    threshold_description=f">= {cfg.high_wind_moderate_kmh:.1f} km/h (preliminary moderate threshold)",
                    explanation=f"Maximum daily wind speed forecast reaches {max_wind:.1f} km/h on {wind_date}, which can increase spray drift and water loss.",
                    precaution="Schedule foliar spraying during calmer hours and check staking/support structures.",
                )
            )

    # 6. High relative humidity favorable to certain fungal diseases (weather condition only — NOT diagnosis!)
    if current is not None and current.relative_humidity_2m is not None:
        rh = current.relative_humidity_2m
        temp = current.temperature_2m
        warm_window = (
            temp is not None
            and cfg.high_humidity_warm_min_c <= temp <= cfg.high_humidity_warm_max_c
        )
        if rh >= cfg.high_humidity_high_pct and warm_window:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HUMIDITY_FUNGAL_WATCH_HIGH",
                    rule_version=RULE_ENGINE_VERSION,
                    category="High Humidity (Fungal-Favorable Conditions)",
                    severity="high",
                    period=current.time or "current",
                    measurement_name="relative_humidity_2m",
                    measured_value=round(rh, 1),
                    measurement_unit="%",
                    threshold_description=(
                        f">= {cfg.high_humidity_high_pct:.0f}% RH with temperature "
                        f"{cfg.high_humidity_warm_min_c:.0f}–{cfg.high_humidity_warm_max_c:.0f} °C (preliminary)"
                    ),
                    explanation=(
                        f"Current humidity is {rh:.0f}% at {temp:.1f} °C. Warm, very humid air can favor "
                        "leaf wetness and certain fungal pathogens — this is a weather condition flag, "
                        "NOT proof of crop infection."
                    ),
                    precaution="Inspect dense canopies and lower leaves for early spots or mildew; promote airflow and avoid late-evening overhead watering.",
                )
            )
        elif rh >= cfg.high_humidity_moderate_pct:
            alerts.append(
                AgriculturalRiskAlert(
                    rule_id="HUMIDITY_FUNGAL_WATCH_MODERATE",
                    rule_version=RULE_ENGINE_VERSION,
                    category="High Humidity (Fungal-Favorable Conditions)",
                    severity="moderate",
                    period=current.time or "current",
                    measurement_name="relative_humidity_2m",
                    measured_value=round(rh, 1),
                    measurement_unit="%",
                    threshold_description=f">= {cfg.high_humidity_moderate_pct:.0f}% RH (preliminary moderate threshold)",
                    explanation=(
                        f"Current relative humidity is {rh:.0f}%. Prolonged elevated humidity may favor "
                        "some fungal diseases in susceptible crops, though it does not confirm infection."
                    ),
                    precaution="Monitor susceptible foliage during humid spells and ensure adequate spacing/ventilation.",
                )
            )

    # Sort highest severity first for clear display
    alerts.sort(key=lambda a: SEVERITY_RANK[a.severity], reverse=True)
    return alerts
