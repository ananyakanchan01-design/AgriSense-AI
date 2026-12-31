import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  BookOpenCheck,
  CloudSun,
  History,
  Info,
  Leaf,
  MapPin,
  RefreshCw,
  Sprout,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getDashboardSummary } from "../api/dashboard";
import { parseApiError } from "../api/client";
import { EmptyState, ErrorBanner, LoadingState } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import { useSelectedLocation } from "../context/LocationContext";
import type { DashboardSummaryResponse } from "../types/dashboard";
import { formatPercent, formatScore, formatTimestamp, titleCase } from "../utils/format";

export default function Dashboard() {
  const { location } = useSelectedLocation();
  const [data, setData] = useState<DashboardSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const loadSummary = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setError(null);
    try {
      const resp = await getDashboardSummary({
        latitude: location?.latitude,
        longitude: location?.longitude,
        history_limit: 100,
        signal: controller.signal,
      });
      setData(resp);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      if (err && typeof err === "object" && "code" in err && (err as { code?: string }).code === "ERR_CANCELED") {
        return;
      }
      setData(null);
      setError(parseApiError(err).message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, [location?.latitude, location?.longitude]);

  useEffect(() => {
    void loadSummary();
    return () => abortRef.current?.abort();
  }, [loadSummary]);

  const todayLabel = new Date().toLocaleDateString(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });

  if (loading && !data) {
    return <LoadingState label="Loading unified AgriSense AI dashboard…" />;
  }

  const cropReady = data?.models_loaded.crop_recommendation ?? false;
  const diseaseReady = data?.models_loaded.disease_detection ?? false;
  const weatherReady = data?.weather.available ?? false;
  const ragReady = data?.assistant.available ?? false;
  const liveCount = data ? Object.values(data.models_loaded).filter(Boolean).length : 0;

  const capabilities = [
    {
      title: "Crop Recommendation",
      to: "/crop-recommendation",
      icon: Sprout,
      ready: cropReady,
      badgeText: cropReady ? "Live" : "Unavailable",
      description:
        "Predict suitable crops from NPK, pH, temperature, humidity, and rainfall using Random Forest.",
      metric:
        data?.metrics_snapshot.crop_test_macro_f1 !== null &&
        data?.metrics_snapshot.crop_test_macro_f1 !== undefined
          ? `Test Macro F1: ${formatScore(data.metrics_snapshot.crop_test_macro_f1, 4)}`
          : "Metrics unavailable",
    },
    {
      title: "Plant Disease Detection",
      to: "/disease-detection",
      icon: Leaf,
      ready: diseaseReady,
      badgeText: diseaseReady ? "Live" : "Unavailable",
      description:
        "Classify 38 PlantVillage leaf classes with MobileNetV3-Small and real Grad-CAM overlays.",
      metric:
        data?.metrics_snapshot.disease_test_macro_f1 !== null &&
        data?.metrics_snapshot.disease_test_macro_f1 !== undefined
          ? `Test Macro F1: ${formatScore(data.metrics_snapshot.disease_test_macro_f1, 4)}`
          : "Model checkpoint pending",
    },
    {
      title: "Weather Intelligence",
      to: "/weather",
      icon: CloudSun,
      ready: Boolean(data?.models_loaded.weather_risk_rules),
      badgeText: weatherReady
        ? `${data?.weather.current?.temperature_2m ?? "—"} °C`
        : "Select Location",
      description:
        "Live Open-Meteo conditions, 7-day forecast, and rule-based Green/Yellow/Red risk flags.",
      metric: weatherReady
        ? `Risk: ${data?.weather.overall_severity?.toUpperCase() ?? "—"}`
        : "No location selected yet",
    },
    {
      title: "AI Farming Assistant",
      to: "/assistant",
      icon: BookOpenCheck,
      ready: ragReady,
      badgeText: ragReady ? "RAG Ready" : "Index Pending",
      description:
        "Citation-backed agricultural Q&A over verified extension documents (extractive retrieval).",
      metric: ragReady
        ? `${data?.assistant.documents_indexed ?? 0} docs · ${data?.assistant.chunks_indexed ?? 0} chunks`
        : "Run build_rag_index.py",
    },
  ];

  const cropChartData =
    data?.crop_distribution.map((c) => ({ label: titleCase(c.label), count: c.count })) ?? [];
  const diseaseChartData =
    data?.disease_distribution.map((d) => ({ label: titleCase(d.label), count: d.count })) ?? [];
  const weatherTempData =
    data?.weather.daily.map((d) => ({
      day: d.date.slice(5),
      maxTemp: d.temperature_2m_max,
      minTemp: d.temperature_2m_min,
      rainMm: d.precipitation_sum,
    })) ?? [];
  const activityData = data?.activity_by_date ?? [];

  return (
    <div className="space-y-6">
      {/* A. Overview Header */}
      <section className="card-surface overflow-hidden">
        <div className="flex flex-col justify-between gap-4 bg-forest-950 px-6 py-6 text-white sm:flex-row sm:items-center">
          <div>
            <p className="text-xs font-medium text-emerald-200/80">{todayLabel}</p>
            <h2 className="mt-1 text-2xl font-semibold tracking-tight">
              Welcome to AgriSense AI
            </h2>
            <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-emerald-100/90">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-forest-800 px-3 py-1">
                <MapPin className="h-3.5 w-3.5" />
                {location
                  ? `${location.name}${location.admin1 ? `, ${location.admin1}` : ""}`
                  : "No farm location selected"}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-forest-800 px-3 py-1">
                {liveCount} / 4 AI modules live
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-forest-800 px-3 py-1">
                {data?.total_predictions_in_window ?? 0} saved predictions
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              to="/weather"
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-700/80 bg-forest-900 px-3.5 py-2 text-xs font-medium text-emerald-100 hover:bg-forest-800"
            >
              <MapPin className="h-3.5 w-3.5" />
              {location ? "Change Location" : "Select Location"}
            </Link>
            <button
              type="button"
              onClick={() => void loadSummary()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        </div>

        <div className="flex items-start gap-2.5 border-t border-[#e3eae5] bg-sky-50/70 px-6 py-2.5 text-xs text-sky-900">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
          <p>
            {data?.auth_notice ??
              "Authentication is not implemented yet; dashboard shows local development records and live service status."}
          </p>
        </div>
      </section>

      {error && (
        <ErrorBanner
          title="Could not load unified dashboard summary"
          message={error}
          onRetry={() => void loadSummary()}
        />
      )}

      {/* B. AI Capabilities */}
      <section>
        <h2 className="mb-3 text-base font-semibold text-stone-900">AI Modules &amp; Readiness</h2>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {capabilities.map(({ title, to, icon: Icon, ready, badgeText, description, metric }) => (
            <Link
              key={to}
              to={to}
              className="card-surface group flex flex-col justify-between p-5 transition hover:border-forest-500 hover:shadow-md"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sage-50 text-forest-700">
                    <Icon className="h-5 w-5" />
                  </div>
                  <StatusBadge tone={ready ? "green" : "amber"} dot>
                    {badgeText}
                  </StatusBadge>
                </div>
                <h3 className="mt-3.5 font-semibold text-stone-900">{title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-stone-600">{description}</p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-[#eef3ef] pt-3 text-xs">
                <span className="font-medium text-stone-500">{metric}</span>
                <ArrowRight className="h-4 w-4 text-forest-700 transition group-hover:translate-x-0.5" />
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* C. Farm Intelligence Summary */}
      <section className="grid gap-4 md:grid-cols-3">
        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
            Latest Crop Recommendation
          </p>
          {data?.latest_crop_prediction ? (
            <>
              <p className="mt-2 text-2xl font-semibold text-forest-900">
                {titleCase(data.latest_crop_prediction.predicted_label)}
              </p>
              <p className="mt-1 text-xs text-stone-600">
                Confidence: {formatPercent(data.latest_crop_prediction.confidence, 2)} ·{" "}
                {data.latest_crop_prediction.model_name}
              </p>
              <p className="mt-1 text-[11px] text-stone-400">
                {formatTimestamp(data.latest_crop_prediction.created_at)}
              </p>
            </>
          ) : (
            <p className="mt-2 text-sm text-stone-500">
              No crop recommendations recorded yet.{" "}
              <Link to="/crop-recommendation" className="font-medium text-forest-700 underline">
                Run one now
              </Link>
              .
            </p>
          )}
        </div>

        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
            Latest Disease Analysis
          </p>
          {data?.latest_disease_prediction ? (
            <>
              <p className="mt-2 text-lg font-semibold text-forest-900">
                {titleCase(data.latest_disease_prediction.predicted_label)}
              </p>
              <p className="mt-1 text-xs text-stone-600">
                Confidence: {formatPercent(data.latest_disease_prediction.confidence, 2)} ·{" "}
                {data.latest_disease_prediction.model_name}
              </p>
              <p className="mt-1 text-[11px] text-stone-400">
                {formatTimestamp(data.latest_disease_prediction.created_at)}
              </p>
            </>
          ) : (
            <p className="mt-2 text-sm text-stone-500">
              No leaf scans saved yet.{" "}
              <Link to="/disease-detection" className="font-medium text-forest-700 underline">
                Upload a leaf image
              </Link>
              .
            </p>
          )}
        </div>

        <div className="card-surface p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
            Weather &amp; Active Alerts
          </p>
          {weatherReady && data?.weather.current ? (
            <>
              <div className="mt-2 flex items-baseline gap-2">
                <p className="text-2xl font-semibold text-stone-900">
                  {data.weather.current.temperature_2m ?? "—"} °C
                </p>
                <span className="text-xs text-stone-600">
                  {data.weather.current.weather_description}
                </span>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                <StatusBadge
                  tone={
                    data.weather.overall_severity === "high"
                      ? "red"
                      : data.weather.overall_severity === "moderate"
                        ? "amber"
                        : "green"
                  }
                >
                  {data.weather.alerts.length} alert{data.weather.alerts.length === 1 ? "" : "s"} (
                  {data.weather.overall_severity?.toUpperCase()})
                </StatusBadge>
                <span className="text-stone-500">
                  RH {data.weather.current.relative_humidity_2m ?? "—"}%
                </span>
              </div>
            </>
          ) : (
            <div className="mt-2 flex items-start gap-2 text-sm text-stone-500">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
              <span>
                {data?.weather.error ?? "Select a location to see live weather and alerts."}{" "}
                <Link to="/weather" className="font-medium text-forest-700 underline">
                  Open Weather
                </Link>
              </span>
            </div>
          )}
        </div>
      </section>

      {/* D. Analytics Charts (100% Real Data Only) */}
      <section className="grid gap-6 lg:grid-cols-2">
        {/* 1. Crop Distribution */}
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold text-stone-900">Crop Recommendation History</h3>
          <p className="text-xs text-stone-500">Historical persisted database counts</p>
          <div className="mt-4">
            {cropChartData.length === 0 ? (
              <EmptyState
                title="No crop predictions yet"
                description="Submit soil values on Crop Recommendation to populate this chart."
              />
            ) : (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={cropChartData} margin={{ top: 4, right: 12, left: -16, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#526058" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#526058" }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Predictions" fill="#216345" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>

        {/* 2. Disease Distribution */}
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold text-stone-900">Disease Detection by Class</h3>
          <p className="text-xs text-stone-500">Historical saved leaf predictions</p>
          <div className="mt-4">
            {diseaseChartData.length === 0 ? (
              <EmptyState
                title="No disease scans saved yet"
                description="Upload a leaf image on Disease Detection to record real predictions."
              />
            ) : (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={diseaseChartData} margin={{ top: 4, right: 12, left: -16, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#526058" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#526058" }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Scans" fill="#b45309" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>

        {/* 3. Weather Temp Forecast */}
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold text-stone-900">7-Day Temperature Forecast (°C)</h3>
          <p className="text-xs text-stone-500">Open-Meteo forecast (not historical observation)</p>
          <div className="mt-4">
            {weatherTempData.length === 0 ? (
              <EmptyState
                title="No location selected"
                description="Choose a city or farm location on the Weather page to display temperature trends."
              />
            ) : (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={weatherTempData} margin={{ top: 4, right: 12, left: -16, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" />
                    <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#526058" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#526058" }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Line type="monotone" dataKey="maxTemp" name="Max °C" stroke="#b45309" strokeWidth={2} />
                    <Line type="monotone" dataKey="minTemp" name="Min °C" stroke="#216345" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>

        {/* 4. Rainfall Forecast */}
        <div className="card-surface p-5">
          <h3 className="text-sm font-semibold text-stone-900">7-Day Rainfall Forecast (mm)</h3>
          <p className="text-xs text-stone-500">Open-Meteo daily precipitation sum forecast</p>
          <div className="mt-4">
            {weatherTempData.length === 0 ? (
              <EmptyState
                title="No location selected"
                description="Choose a location on the Weather page to view forecasted rainfall totals."
              />
            ) : (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weatherTempData} margin={{ top: 4, right: 12, left: -16, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
                    <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#526058" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#526058" }} />
                    <Tooltip />
                    <Bar dataKey="rainMm" name="Rainfall (mm)" fill="#0284c7" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>

        {/* 5. Prediction Activity Over Time */}
        <div className="card-surface p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-stone-900">Prediction Activity Over Time</h3>
          <p className="text-xs text-stone-500">Historical daily prediction count from database timestamps</p>
          <div className="mt-4">
            {activityData.length === 0 ? (
              <EmptyState
                title="No prediction activity yet"
                description="Run crop or disease predictions to see daily usage over time."
              />
            ) : (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={activityData} margin={{ top: 4, right: 12, left: -16, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#526058" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#526058" }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Bar dataKey="crop_count" stackId="a" name="Crop" fill="#216345" />
                    <Bar dataKey="disease_count" stackId="a" name="Disease" fill="#b45309" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* E. Recent Activity */}
      <section className="card-surface p-6">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-stone-900">Recent Prediction Activity</h2>
            <p className="text-xs text-stone-500">Latest real database rows across all AI modules.</p>
          </div>
          <Link
            to="/prediction-history"
            className="inline-flex items-center gap-1 text-xs font-medium text-forest-700 hover:text-forest-900"
          >
            <History className="h-3.5 w-3.5" /> View All
          </Link>
        </div>

        {!data?.recent_activity.length ? (
          <p className="mt-4 text-sm text-stone-500">No predictions saved yet.</p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full divide-y divide-[#e8efe9] text-sm">
              <thead>
                <tr className="text-left text-xs font-semibold uppercase tracking-wide text-stone-500">
                  <th className="py-2.5 pr-4">Prediction</th>
                  <th className="py-2.5 pr-4">Module</th>
                  <th className="py-2.5 pr-4">Model</th>
                  <th className="py-2.5 pr-4">Confidence</th>
                  <th className="py-2.5">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#f0f4f1]">
                {data.recent_activity.map((item) => (
                  <tr key={item.id} className="hover:bg-sage-50/50">
                    <td className="py-3 pr-4 font-medium text-stone-900">
                      {titleCase(item.predicted_label)}
                    </td>
                    <td className="py-3 pr-4 text-stone-600">{titleCase(item.module)}</td>
                    <td className="py-3 pr-4 text-xs text-stone-600">
                      {item.model_name} ({item.model_version})
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge tone="green">{formatPercent(item.confidence)}</StatusBadge>
                    </td>
                    <td className="py-3 text-xs text-stone-500">
                      {formatTimestamp(item.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
