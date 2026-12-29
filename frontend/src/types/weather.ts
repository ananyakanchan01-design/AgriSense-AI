export type RiskSeverity = "low" | "moderate" | "high";

export interface GeocodeLocation {
  id: number | null;
  name: string;
  country: string | null;
  country_code: string | null;
  admin1: string | null;
  admin2: string | null;
  latitude: number;
  longitude: number;
  timezone: string | null;
  elevation: number | null;
  population: number | null;
}

export interface GeocodeResponse {
  success: boolean;
  query: string;
  count: number;
  results: GeocodeLocation[];
  source: string;
  attribution: string;
  retrieved_at: string;
}

export interface CurrentWeatherData {
  time: string | null;
  temperature_2m: number | null;
  relative_humidity_2m: number | null;
  apparent_temperature: number | null;
  precipitation: number | null;
  rain: number | null;
  weather_code: number | null;
  weather_description: string | null;
  wind_speed_10m: number | null;
  wind_direction_10m: number | null;
  cloud_cover: number | null;
  units: {
    temperature_2m: string | null;
    relative_humidity_2m: string | null;
    apparent_temperature: string | null;
    precipitation: string | null;
    rain: string | null;
    wind_speed_10m: string | null;
    wind_direction_10m: string | null;
    cloud_cover: string | null;
  };
}

export interface DailyForecastItem {
  date: string;
  temperature_2m_max: number | null;
  temperature_2m_min: number | null;
  precipitation_sum: number | null;
  precipitation_probability_max: number | null;
  wind_speed_10m_max: number | null;
  weather_code: number | null;
  weather_description: string | null;
  sunrise: string | null;
  sunset: string | null;
}

export interface HourlyTrendPoint {
  time: string;
  temperature_2m: number | null;
  relative_humidity_2m: number | null;
  precipitation: number | null;
}

export interface AgriculturalRiskAlert {
  rule_id: string;
  rule_version: string;
  category: string;
  severity: RiskSeverity;
  period: string;
  measurement_name: string;
  measured_value: number;
  measurement_unit: string;
  threshold_description: string;
  explanation: string;
  precaution: string;
  is_weather_hazard_not_diagnosis: boolean;
}

export interface WeatherSummaryResponse {
  success: boolean;
  latitude: number;
  longitude: number;
  timezone: string | null;
  timezone_abbreviation: string | null;
  current: CurrentWeatherData;
  daily: DailyForecastItem[];
  daily_units: {
    temperature_2m_max: string | null;
    temperature_2m_min: string | null;
    precipitation_sum: string | null;
    precipitation_probability_max: string | null;
    wind_speed_10m_max: string | null;
  };
  hourly_trends: HourlyTrendPoint[];
  risks: AgriculturalRiskAlert[];
  overall_severity: RiskSeverity;
  rule_version: string;
  risk_disclaimer: string;
  source: string;
  attribution: string;
  retrieved_at: string;
  cached: boolean;
}
