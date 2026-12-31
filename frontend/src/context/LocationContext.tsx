import { createContext, useCallback, useContext, useState } from "react";
import type { GeocodeLocation } from "../types/weather";

const STORAGE_KEY = "agrisense_selected_location_v1";

interface LocationContextValue {
  location: GeocodeLocation | null;
  setLocation: (loc: GeocodeLocation | null) => void;
  clearLocation: () => void;
}

const LocationContext = createContext<LocationContextValue | null>(null);

function readStoredLocation(): GeocodeLocation | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<GeocodeLocation>;
    if (
      typeof parsed.latitude === "number" &&
      typeof parsed.longitude === "number" &&
      typeof parsed.name === "string"
    ) {
      return parsed as GeocodeLocation;
    }
    return null;
  } catch {
    return null;
  }
}

export function LocationProvider({ children }: { children: React.ReactNode }) {
  const [location, setLocationState] = useState<GeocodeLocation | null>(() =>
    readStoredLocation()
  );

  const setLocation = useCallback((loc: GeocodeLocation | null) => {
    setLocationState(loc);
    try {
      if (loc) {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(loc));
      } else {
        window.localStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Ignore storage quota/privacy mode failures
    }
  }, []);

  const clearLocation = useCallback(() => setLocation(null), [setLocation]);

  return (
    <LocationContext.Provider value={{ location, setLocation, clearLocation }}>
      {children}
    </LocationContext.Provider>
  );
}

export function useSelectedLocation(): LocationContextValue {
  const ctx = useContext(LocationContext);
  if (!ctx) {
    throw new Error("useSelectedLocation must be used within LocationProvider");
  }
  return ctx;
}
