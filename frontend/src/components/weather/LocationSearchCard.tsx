import { useState } from "react";
import { Loader2, LocateFixed, MapPin, Search } from "lucide-react";
import type { GeocodeLocation } from "../../types/weather";

interface LocationSearchCardProps {
  results: GeocodeLocation[];
  searching: boolean;
  searchError: string | null;
  hasSearched: boolean;
  selectedLocation: GeocodeLocation | null;
  onSearch: (query: string) => Promise<void>;
  onSelect: (loc: GeocodeLocation) => Promise<void>;
}

export function LocationSearchCard({
  results,
  searching,
  searchError,
  hasSearched,
  selectedLocation,
  onSearch,
  onSelect,
}: LocationSearchCardProps) {
  const [query, setQuery] = useState("");
  const [geoError, setGeoError] = useState<string | null>(null);
  const [locating, setLocating] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setGeoError(null);
    void onSearch(query);
  };

  const handleUseCurrentLocation = () => {
    setGeoError(null);
    if (!navigator.geolocation) {
      setGeoError("Browser geolocation is not supported on this device.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        const loc: GeocodeLocation = {
          id: null,
          name: "Current Location",
          country: null,
          country_code: null,
          admin1: null,
          admin2: null,
          latitude: Number(pos.coords.latitude.toFixed(4)),
          longitude: Number(pos.coords.longitude.toFixed(4)),
          timezone: null,
          elevation: null,
          population: null,
        };
        void onSelect(loc);
      },
      (err) => {
        setLocating(false);
        if (err.code === err.PERMISSION_DENIED) {
          setGeoError("Location permission was denied. You can search by city or town name instead.");
        } else {
          setGeoError("Unable to retrieve your current coordinates. Please search by city name.");
        }
      },
      { timeout: 10000 }
    );
  };

  return (
    <section className="card-surface p-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-stone-900">Select Location</h2>
          <p className="text-xs text-stone-500">
            Powered by Open-Meteo Geocoding API. Precise location sharing is completely optional.
          </p>
        </div>

        <button
          type="button"
          onClick={handleUseCurrentLocation}
          disabled={locating}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-[#cfe0d6] bg-white px-3.5 py-2 text-xs font-medium text-forest-800 transition hover:bg-sage-50 disabled:opacity-60"
        >
          {locating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <LocateFixed className="h-3.5 w-3.5" />}
          Use My Location (Optional)
        </button>
      </div>

      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search city or town (e.g., Pune, Nashik, Ludhiana, Thanjavur)"
            className="w-full rounded-xl border border-[#d4e1d9] bg-white py-2.5 pl-10 pr-4 text-sm text-stone-900 outline-none focus:border-forest-600 focus:ring-2 focus:ring-emerald-100"
          />
        </div>
        <button
          type="submit"
          disabled={searching}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-forest-800 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-forest-900 disabled:opacity-60"
        >
          {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
          Search
        </button>
      </form>

      {searchError && <p className="mt-2 text-xs text-red-600">{searchError}</p>}
      {geoError && <p className="mt-2 text-xs text-amber-800">{geoError}</p>}

      {results.length > 0 && (
        <ul className="mt-3 divide-y divide-[#e8efe9] overflow-hidden rounded-xl border border-[#dbe7df] bg-sage-50/40">
          {results.map((loc, idx) => (
            <li key={`${loc.id ?? idx}-${loc.latitude}-${loc.longitude}`}>
              <button
                type="button"
                onClick={() => void onSelect(loc)}
                className="flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left text-sm transition hover:bg-sage-100/70"
              >
                <div className="min-w-0">
                  <p className="truncate font-medium text-stone-900">
                    {loc.name}
                    {loc.admin1 ? `, ${loc.admin1}` : ""}
                    {loc.country ? ` · ${loc.country}` : ""}
                  </p>
                  <p className="font-mono text-[11px] text-stone-500">
                    {loc.latitude.toFixed(4)}, {loc.longitude.toFixed(4)}
                    {loc.timezone ? ` · ${loc.timezone}` : ""}
                  </p>
                </div>
                <span className="shrink-0 text-xs font-medium text-forest-700">Select</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {hasSearched && !searching && results.length === 0 && !searchError && (
        <p className="mt-3 text-xs text-stone-500">
          No matching locations found from Open-Meteo Geocoding. Try another city or town name.
        </p>
      )}

      {selectedLocation && (
        <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl bg-sage-50 px-3.5 py-2.5 text-xs text-forest-900">
          <MapPin className="h-4 w-4 text-forest-700" />
          <span className="font-semibold">
            {selectedLocation.name}
            {selectedLocation.admin1 ? `, ${selectedLocation.admin1}` : ""}
            {selectedLocation.country ? ` (${selectedLocation.country})` : ""}
          </span>
          <span className="font-mono text-stone-600">
            [{selectedLocation.latitude.toFixed(4)}, {selectedLocation.longitude.toFixed(4)}]
          </span>
        </div>
      )}
    </section>
  );
}
