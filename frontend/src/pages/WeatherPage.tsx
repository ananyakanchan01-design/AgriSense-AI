import { CloudRain, Droplets, RefreshCw, Thermometer, Wind } from "lucide-react";
import { EmptyState, ErrorBanner, LoadingState } from "../components/common/StateBanner";
import { LocationSearchCard } from "../components/weather/LocationSearchCard";
import { WeatherAlertsPanel } from "../components/weather/WeatherAlertsPanel";
import { WeatherCharts } from "../components/weather/WeatherCharts";
import { useWeather } from "../hooks/useWeather";

export default function WeatherPage() {
  const {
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
  } = useWeather();

  const fmt = (val: number | null | undefined, unit = "") =>
    val === null || val === undefined ? "—" : `${val}${unit}`;

  return (
    <div className="space-y-6">
      <LocationSearchCard
        results={results}
        searching={searching}
        searchError={searchError}
        hasSearched={hasSearched}
        selectedLocation={selectedLocation}
        onSearch={runSearch}
        onSelect={loadForLocation}
      />

      {loading && <LoadingState label="Fetching live weather from Open-Meteo…" />}

      {error && (
        <ErrorBanner
          title="Unable to load weather data"
          message={error}
          onRetry={() => void refresh()}
        />
      )}

      {!loading && !error && !summary && (
        <EmptyState
          title="Search a location to view real-time weather"
          description="Enter a city or town name above (or use optional browser location) to fetch live observations, a 7-day forecast, and rule-based agricultural risk alerts from Open-Meteo."
        />
      )}

      {summary && !loading && (
        <>
          {/* Current Weather Card */}
          <section className="card-surface overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 bg-forest-950 px-6 py-5 text-white">
              <div>
                <p className="text-xs text-emerald-200/80">
                  Current Observations · {summary.timezone ?? "Local time"}
                  {summary.current.time ? ` (${summary.current.time})` : ""}
                </p>
                <div className="mt-1 flex flex-wrap items-baseline gap-3">
                  <p className="text-4xl font-semibold tracking-tight">
                    {fmt(summary.current.temperature_2m, ` ${summary.current.units.temperature_2m ?? "°C"}`)}
                  </p>
                  <span className="text-sm text-emerald-100">
                    {summary.current.weather_description ?? "—"}
                  </span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => void refresh()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-700/80 bg-forest-900 px-3.5 py-2 text-xs font-medium text-emerald-100 hover:bg-forest-800"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </button>
            </div>

            <div className="grid gap-3 p-5 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl bg-sage-50/80 p-3.5">
                <div className="flex items-center gap-2 text-xs text-stone-500">
                  <Thermometer className="h-4 w-4 text-forest-700" />
                  Feels Like
                </div>
                <p className="mt-1.5 text-lg font-semibold text-stone-900">
                  {fmt(summary.current.apparent_temperature, ` ${summary.current.units.apparent_temperature ?? "°C"}`)}
                </p>
              </div>
              <div className="rounded-xl bg-sage-50/80 p-3.5">
                <div className="flex items-center gap-2 text-xs text-stone-500">
                  <Droplets className="h-4 w-4 text-sky-600" />
                  Relative Humidity
                </div>
                <p className="mt-1.5 text-lg font-semibold text-stone-900">
                  {fmt(summary.current.relative_humidity_2m, ` ${summary.current.units.relative_humidity_2m ?? "%"}`)}
                </p>
              </div>
              <div className="rounded-xl bg-sage-50/80 p-3.5">
                <div className="flex items-center gap-2 text-xs text-stone-500">
                  <CloudRain className="h-4 w-4 text-sky-600" />
                  Current Rainfall
                </div>
                <p className="mt-1.5 text-lg font-semibold text-stone-900">
                  {fmt(summary.current.rain, ` ${summary.current.units.rain ?? "mm"}`)}
                </p>
              </div>
              <div className="rounded-xl bg-sage-50/80 p-3.5">
                <div className="flex items-center gap-2 text-xs text-stone-500">
                  <Wind className="h-4 w-4 text-forest-700" />
                  Wind Speed
                </div>
                <p className="mt-1.5 text-lg font-semibold text-stone-900">
                  {fmt(summary.current.wind_speed_10m, ` ${summary.current.units.wind_speed_10m ?? "km/h"}`)}
                </p>
              </div>
            </div>
          </section>

          {/* Risk Alerts */}
          <WeatherAlertsPanel
            alerts={summary.risks}
            overallSeverity={summary.overall_severity}
            ruleVersion={summary.rule_version}
            disclaimer={summary.risk_disclaimer}
          />

          {/* 7-Day Forecast Table */}
          <section className="card-surface p-6">
            <h2 className="text-base font-semibold text-stone-900">7-Day Forecast</h2>
            <p className="text-xs text-stone-500">
              Rainfall amount ({summary.daily_units.precipitation_sum ?? "mm"}) and rain probability (
              {summary.daily_units.precipitation_probability_max ?? "%"}) are reported separately.
            </p>
            <div className="mt-4 overflow-x-auto">
              <table className="min-w-full divide-y divide-[#e8efe9] text-sm">
                <thead>
                  <tr className="text-left text-xs font-semibold uppercase tracking-wide text-stone-500">
                    <th className="py-2.5 pr-4">Date</th>
                    <th className="py-2.5 pr-4">Condition</th>
                    <th className="py-2.5 pr-4">Min / Max</th>
                    <th className="py-2.5 pr-4">Rain Prob.</th>
                    <th className="py-2.5 pr-4">Rainfall</th>
                    <th className="py-2.5">Max Wind</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#f0f4f1]">
                  {summary.daily.map((day) => (
                    <tr key={day.date} className="hover:bg-sage-50/40">
                      <td className="py-3 pr-4 font-mono text-xs text-stone-700">{day.date}</td>
                      <td className="py-3 pr-4 text-stone-800">{day.weather_description ?? "—"}</td>
                      <td className="py-3 pr-4 font-medium text-stone-900">
                        {fmt(day.temperature_2m_min, "°")} / {fmt(day.temperature_2m_max, "°C")}
                      </td>
                      <td className="py-3 pr-4 text-stone-600">
                        {fmt(day.precipitation_probability_max, "%")}
                      </td>
                      <td className="py-3 pr-4 text-sky-700 font-medium">
                        {fmt(day.precipitation_sum, " mm")}
                      </td>
                      <td className="py-3 text-stone-600">
                        {fmt(day.wind_speed_10m_max, " km/h")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Charts */}
          <WeatherCharts daily={summary.daily} hourly={summary.hourly_trends} />

          {/* Open-Meteo Attribution */}
          <p className="text-center text-xs text-stone-500">
            <a
              href="https://open-meteo.com/"
              target="_blank"
              rel="noreferrer"
              className="font-medium text-forest-700 underline underline-offset-2 hover:text-forest-900"
            >
              Weather data by Open-Meteo
            </a>{" "}
            · Retrieved {new Date(summary.retrieved_at).toLocaleString()}
            {summary.cached ? " (cached)" : ""}
          </p>
        </>
      )}
    </div>
  );
}
