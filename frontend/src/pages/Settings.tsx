import { useEffect, useState } from "react";
import { CheckCircle2, Database, Server, ShieldAlert } from "lucide-react";
import { API_BASE_URL, parseApiError } from "../api/client";
import { getHealth } from "../api/health";
import { getModelsStatus } from "../api/models";
import { StatusBadge } from "../components/common/StatusBadge";
import type { HealthResponse, ModelsStatusResponse } from "../types/api";

export default function Settings() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [models, setModels] = useState<ModelsStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([getHealth(), getModelsStatus()])
      .then(([h, m]) => {
        setHealth(h);
        setModels(m);
      })
      .catch((err) => setError(parseApiError(err).message));
  }, []);

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="card-surface p-6">
        <div className="flex items-center gap-2.5">
          <Server className="h-5 w-5 text-forest-700" />
          <h2 className="text-base font-semibold text-stone-900">API Connection</h2>
        </div>

        <dl className="mt-4 space-y-3 text-sm">
          <div className="flex items-center justify-between rounded-xl bg-sage-50 px-3.5 py-2.5">
            <dt className="text-stone-600">VITE_API_BASE_URL</dt>
            <dd className="font-mono text-xs text-stone-900">{API_BASE_URL}</dd>
          </div>
          <div className="flex items-center justify-between rounded-xl bg-sage-50 px-3.5 py-2.5">
            <dt className="text-stone-600">Environment</dt>
            <dd className="font-medium text-stone-900">{health?.environment ?? "Unknown"}</dd>
          </div>
          <div className="flex items-center justify-between rounded-xl bg-sage-50 px-3.5 py-2.5">
            <dt className="text-stone-600">API Version</dt>
            <dd className="font-medium text-stone-900">{health ? `v${health.version}` : "—"}</dd>
          </div>
          <div className="flex items-center justify-between rounded-xl bg-sage-50 px-3.5 py-2.5">
            <dt className="flex items-center gap-1.5 text-stone-600">
              <Database className="h-4 w-4 text-forest-700" />
              Database
            </dt>
            <dd>
              <StatusBadge tone={health?.database_connected ? "green" : "red"} dot>
                {health?.database_connected ? "Connected" : error ? "Offline" : "Unknown"}
              </StatusBadge>
            </dd>
          </div>
        </dl>

        {error && <p className="mt-3 text-xs text-red-600">{error}</p>}
      </section>

      <section className="card-surface p-6">
        <div className="flex items-center gap-2.5">
          <CheckCircle2 className="h-5 w-5 text-forest-700" />
          <h2 className="text-base font-semibold text-stone-900">Loaded Model Diagnostics</h2>
        </div>

        <div className="mt-4 space-y-3 text-sm">
          <div className="rounded-xl border border-[#e3eae5] p-3.5">
            <div className="flex items-center justify-between">
              <span className="font-medium text-stone-900">Crop Recommendation</span>
              <StatusBadge tone={models?.models.crop_recommendation.available ? "green" : "amber"}>
                {models?.models.crop_recommendation.available ? "Loaded" : "Unavailable"}
              </StatusBadge>
            </div>
            <p className="mt-1 text-xs text-stone-600">
              {models?.models.crop_recommendation.model_name ?? "—"} ·{" "}
              {models?.models.crop_recommendation.model_version ?? "—"}
            </p>
          </div>

          <div className="rounded-xl border border-[#e3eae5] p-3.5">
            <div className="flex items-center justify-between">
              <span className="font-medium text-stone-900">Disease Detection</span>
              <StatusBadge tone={models?.models.disease_detection.available ? "green" : "amber"}>
                {models?.models.disease_detection.available ? "Loaded" : "Unavailable"}
              </StatusBadge>
            </div>
            <p className="mt-1 break-all text-xs text-stone-600">
              {models?.models.disease_detection.error ??
                `${models?.models.disease_detection.model_name ?? ""} ready`}
            </p>
          </div>
        </div>
      </section>

      <section className="card-surface p-6 lg:col-span-2">
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <h2 className="text-base font-semibold text-stone-900">Security &amp; Upcoming Roadmap</h2>
            <p className="mt-1 text-sm text-stone-600">
              No secret keys are stored or exposed in the frontend bundle. Only the public{" "}
              <code className="rounded bg-sage-50 px-1 py-0.5 text-xs">VITE_API_BASE_URL</code> is
              read by Vite.
            </p>
            <ul className="mt-3 grid gap-2 text-xs text-stone-600 sm:grid-cols-2">
              <li className="rounded-xl bg-sage-50/80 px-3.5 py-2.5">
                <strong>Day 6:</strong> Weather intelligence using Open-Meteo and transparent
                Green/Yellow/Red environmental risk alerts.
              </li>
              <li className="rounded-xl bg-sage-50/80 px-3.5 py-2.5">
                <strong>Day 7:</strong> User authentication, account ownership, and scoped
                prediction history.
              </li>
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}
