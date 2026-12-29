import { useCallback, useState } from "react";
import { parseApiError } from "../api/client";
import { getWeatherSummary, searchLocations } from "../services/weatherService";
import type { GeocodeLocation, WeatherSummaryResponse } from "../types/weather";

export function useWeather() {
  const [results, setResults] = useState<GeocodeLocation[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  const [selectedLocation, setSelectedLocation] = useState<GeocodeLocation | null>(null);
  const [summary, setSummary] = useState<WeatherSummaryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runSearch = useCallback(async (query: string) => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setSearchError("Enter at least 2 characters to search.");
      return;
    }
    setSearching(true);
    setSearchError(null);
    setHasSearched(true);
    try {
      const resp = await searchLocations(trimmed, 8);
      setResults(resp.results);
    } catch (err) {
      setResults([]);
      setSearchError(parseApiError(err).message);
    } finally {
      setSearching(false);
    }
  }, []);

  const loadForLocation = useCallback(async (loc: GeocodeLocation) => {
    setSelectedLocation(loc);
    setResults([]);
    setHasSearched(false);
    setLoading(true);
    setError(null);
    try {
      const resp = await getWeatherSummary(loc.latitude, loc.longitude);
      setSummary(resp);
    } catch (err) {
      setSummary(null);
      setError(parseApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, []);

  const refresh = useCallback(async () => {
    if (!selectedLocation) return;
    await loadForLocation(selectedLocation);
  }, [selectedLocation, loadForLocation]);

  return {
    results,
    searching,
    searchError,
    hasSearched,
    selectedLocation,
    summary,
    loading,
    error,
    runSearch,
    loadForLocation,
    refresh,
  };
}
