import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BarChart3,
  History,
  Leaf,
  RefreshCw,
  Sprout,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getHealth } from "../api/health";
import { getModelsMetrics, getModelsStatus } from "../api/models";
import { getPredictionHistory } from "../api/predictions";
import { parseApiError } from "../api/client";
import { MetricCard } from "../components/common/MetricCard";
import { EmptyState, ErrorBanner, LoadingState } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import type {
  HealthResponse,
  ModelsMetricsResponse,
  ModelsStatusResponse,
  PredictionHistoryResponse,
} from "../types/api";
import { formatPercent, formatScore, formatTimestamp, titleCase } from "../utils/format";

export default function Dashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modelsStatus, setModelsStatus] = useState<ModelsStatusResponse | null>(null);
  const [metrics, setMetrics] = useState<ModelsMetricsResponse | null>(null);
  const [history, setHistory] = useState<PredictionHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [hRes, sRes, mRes, pRes] = await Promise.allSettled([
      getHealth(),
      getModelsStatus(),
      getModelsMetrics(),
      getPredictionHistory({ limit: 50 }),
    ]);

    const errors: string[] = [];
    if (hRes.status === "fulfilled") setHealth(hRes.value);
    else {
      setHealth(null);
      errors.push(`Health: ${parseApiError(hRes.reason).message}`);
    }

    if (sRes.status === "fulfilled") setModelsStatus(sRes.value);
    else setModelsStatus(null);

    if (mRes.status === "fulfilled") setMetrics(mRes.value);
    else setMetrics(null);

    if (pRes.status === "fulfilled") setHistory(pRes.value);
    else setHistory(null);

    if (errors.length > 0) setError(errors[0]);
    setLoading(false);
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const cropDistribution = useMemo(() => {
    if (!history?.items?.length) return [];
    const counts = new Map<string, number>();
    for (const item of history.items) {
      if (item.module === "crop_recommendation") {
        counts.set(item.predicted_label, (counts.get(item.predicted_label) ?? 0) + 1);
      }
    }
    return Array.from(counts.entries())
      .map(([crop, count]) => ({ crop: titleCase(crop), count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8);
  }, [history]);

  const cropReady = modelsStatus?.models.crop_recommendation.available ?? false;
  const diseaseReady = modelsStatus?.models.disease_detection.available ?? false;
  const testF1 = metrics?.crop_recommendation.summary?.selected_held_out_test.f1_macro;
  const totalRecent = history?.count ?? 0;

  if (loading && !health && !modelsStatus) {
    return <LoadingState label="Connecting to AgriSense AI backend…" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm text-stone-600">
            Real-time snapshot from FastAPI, SQLAlchemy persistence, and measured model artifacts.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#cfe0d6] bg-white px-3.5 py-2 text-sm font-medium text-forest-800 transition hover:bg-sage-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <ErrorBanner
          title="Backend connection issue"
          message={error}
          onRetry={() => void loadAll()}
        />
      )}

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Backend API"
          value={health ? (health.status === "ok" ? "Healthy" : titleCase(health.status)) : "Offline"}
          subtitle={
            health
              ? `v${health.version} · DB ${health.database_connected ? "connected" : "disconnected"}`
              : "Could not retrieve /api/v1/health"
          }
          icon={Activity}
          badge={
            <StatusBadge tone={health?.status === "ok" ? "green" : "red"} dot>
              {health ? "Live" : "Offline"}
            </StatusBadge>
          }
        />

        <MetricCard
          label="Crop Model"
          value={cropReady ? titleCase(modelsStatus?.models.crop_recommendation.model_name ?? "") : "Unavailable"}
          subtitle={
            cropReady
              ? `${modelsStatus?.models.crop_recommendation.model_version ?? ""} · ${modelsStatus?.models.crop_recommendation.num_classes ?? "—"} classes`
              : modelsStatus?.models.crop_recommendation.error ?? "Not loaded"
          }
          icon={Sprout}
          badge={
            <StatusBadge tone={cropReady ? "green" : "amber"} dot>
              {cropReady ? "Ready" : "Unavailable"}
            </StatusBadge>
          }
        />

        <MetricCard
          label="Disease Model"
          value={diseaseReady ? "Ready" : "Pending"}
          subtitle={
            diseaseReady
              ? modelsStatus?.models.disease_detection.model_name ?? ""
              : "Checkpoint & PyTorch not loaded locally"
          }
          icon={Leaf}
          badge={
            <StatusBadge tone={diseaseReady ? "green" : "amber"} dot>
              {diseaseReady ? "Ready" : "HTTP 503"}
            </StatusBadge>
          }
        />

        <MetricCard
          label="Saved Predictions"
          value={history ? String(totalRecent) : "—"}
          subtitle={
            testF1 !== undefined
              ? `Crop test macro F1: ${formatScore(testF1, 4)}`
              : "Count reflects latest 50 history records"
          }
          icon={BarChart3}
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Distribution chart */}
        <section className="card-surface p-6 lg:col-span-2">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-stone-900">
                Recommended Crops (From History)
              </h2>
              <p className="text-xs text-stone-500">
                Calculated strictly from real persisted database records (latest 50).
              </p>
            </div>
            <Link
              to="/crop-recommendation"
              className="inline-flex items-center gap-1 text-xs font-medium text-forest-700 hover:text-forest-900"
            >
              Run Prediction <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="mt-5">
            {cropDistribution.length === 0 ? (
              <EmptyState
                title="No saved crop recommendations yet"
                description="Submit soil and climate parameters on the Crop Recommendation page to populate this chart with real predictions."
                action={
                  <Link
                    to="/crop-recommendation"
                    className="inline-flex items-center gap-2 rounded-xl bg-forest-800 px-4 py-2 text-sm font-medium text-white hover:bg-forest-900"
                  >
                    <Sprout className="h-4 w-4" />
                    Recommend a Crop
                  </Link>
                }
              />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={cropDistribution} margin={{ top: 8, right: 12, left: -16, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
                    <XAxis dataKey="crop" tick={{ fontSize: 12, fill: "#526058" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#526058" }} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: "0.75rem",
                        border: "1px solid #d7e4dc",
                        fontSize: "12px",
                      }}
                    />
                    <Bar dataKey="count" fill="#216345" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </section>

        {/* Quick actions & module status */}
        <section className="card-surface flex flex-col justify-between p-6">
          <div>
            <h2 className="text-base font-semibold text-stone-900">Module Availability</h2>
            <p className="text-xs text-stone-500">Live status from /api/v1/models/status</p>

            <div className="mt-4 space-y-3">
              <div className="rounded-xl border border-[#e3eae5] bg-sage-50/70 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-stone-900">Crop Recommendation</span>
                  <StatusBadge tone={cropReady ? "green" : "amber"}>
                    {cropReady ? "Active" : "Unavailable"}
                  </StatusBadge>
                </div>
                <p className="mt-1 text-xs text-stone-600">
                  {cropReady
                    ? `Model: ${modelsStatus?.models.crop_recommendation.model_name} (${modelsStatus?.models.crop_recommendation.model_version})`
                    : "Artifact missing or failed to load."}
                </p>
              </div>

              <div className="rounded-xl border border-[#e3eae5] bg-sage-50/70 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-stone-900">Disease Detection</span>
                  <StatusBadge tone={diseaseReady ? "green" : "amber"}>
                    {diseaseReady ? "Active" : "Pending"}
                  </StatusBadge>
                </div>
                <p className="mt-1 text-xs text-stone-600">
                  {diseaseReady
                    ? `Arch: ${modelsStatus?.models.disease_detection.model_name}`
                    : "Train PlantVillage CNN on Colab GPU to enable live predictions & Grad-CAM."}
                </p>
              </div>

              <Link
                to="/weather"
                className="block rounded-xl border border-[#e3eae5] bg-sage-50/70 p-3.5 transition hover:border-forest-500"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-stone-900">Weather Intelligence</span>
                  <StatusBadge tone="green">Active</StatusBadge>
                </div>
                <p className="mt-1 text-xs text-stone-600">
                  Live Open-Meteo weather, 7-day forecast &amp; rule-based risk alerts.
                </p>
              </Link>
            </div>
          </div>

          <div className="mt-5 flex flex-col gap-2">
            <Link
              to="/model-performance"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-forest-800 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-forest-900"
            >
              <BarChart3 className="h-4 w-4" />
              View Model Metrics
            </Link>
            <Link
              to="/disease-detection"
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#cfe0d6] bg-white px-4 py-2.5 text-sm font-medium text-forest-800 transition hover:bg-sage-50"
            >
              <Leaf className="h-4 w-4" />
              Disease Detection Status
            </Link>
          </div>
        </section>
      </div>

      {/* Recent Activity */}
      <section className="card-surface p-6">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-stone-900">Recent Prediction Activity</h2>
            <p className="text-xs text-stone-500">Latest rows from SQLAlchemy prediction_logs.</p>
          </div>
          <Link
            to="/prediction-history"
            className="inline-flex items-center gap-1 text-xs font-medium text-forest-700 hover:text-forest-900"
          >
            <History className="h-3.5 w-3.5" /> View All
          </Link>
        </div>

        {!history?.items?.length ? (
          <p className="mt-4 text-sm text-stone-500">
            No predictions have been recorded yet.
          </p>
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
                {history.items.slice(0, 6).map((item) => (
                  <tr key={item.id} className="hover:bg-sage-50/50">
                    <td className="py-3 pr-4 font-medium text-stone-900">
                      {titleCase(item.predicted_label)}
                    </td>
                    <td className="py-3 pr-4 text-stone-600">{titleCase(item.module)}</td>
                    <td className="py-3 pr-4 text-stone-600">
                      {item.model_name} <span className="text-xs text-stone-400">({item.model_version})</span>
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge tone="green">{formatPercent(item.confidence)}</StatusBadge>
                    </td>
                    <td className="py-3 text-xs text-stone-500">{formatTimestamp(item.created_at)}</td>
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
