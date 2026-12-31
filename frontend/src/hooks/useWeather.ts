import { useCallback, useEffect, useState } from "react";
import { parseApiError } from "../api/client";
import { useSelectedLocation } from "../context/LocationContext";
import { getWeatherSummary, searchLocations } from "../services/weatherService";
import type { GeocodeLocation, WeatherSummaryResponse } from "../types/weather";

export function useWeather() {
  const { location: selectedLocation, setLocation: setGlobalLocation } = useSelectedLocation();
  const [results, setResults] = useState<GeocodeLocation[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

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

  const loadCoords = useCallback(async (lat: number, lon: number) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await getWeatherSummary(lat, lon);
      setSummary(resp);
    } catch (err) {
      setSummary(null);
      setError(parseApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadForLocation = useCallback(
    async (loc: GeocodeLocation) => {
      setGlobalLocation(loc);
      setResults([]);
      setHasSearched(false);
      await loadCoords(loc.latitude, loc.longitude);
    },
    [setGlobalLocation, loadCoords]
  );

  // Sync automatically if a shared location was already chosen on this browser
  useEffect(() => {
    if (selectedLocation && !summary && !loading && !error) {
      void loadCoords(selectedLocation.latitude, selectedLocation.longitude);
    }
  }, [selectedLocation, summary, loading, error, loadCoords]);

  const refresh = useCallback(async () => {
    if (!selectedLocation) return;
    await loadCoords(selectedLocation.latitude, selectedLocation.longitude);
  }, [selectedLocation, loadCoords]);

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
