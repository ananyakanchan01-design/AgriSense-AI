import { apiClient } from "../api/client";
import type { GeocodeResponse, WeatherSummaryResponse } from "../types/weather";

export async function searchLocations(name: string, count = 8): Promise<GeocodeResponse> {
  const { data } = await apiClient.get<GeocodeResponse>("/api/v1/weather/geocode", {
    params: { name: name.trim(), count },
  });
  return data;
}

export async function getWeatherSummary(
  latitude: number,
  longitude: number,
  crop?: string
): Promise<WeatherSummaryResponse> {
  const { data } = await apiClient.get<WeatherSummaryResponse>("/api/v1/weather/summary", {
    params: { latitude, longitude, ...(crop ? { crop } : {}) },
  });
  return data;
}
