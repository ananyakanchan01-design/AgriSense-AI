import { useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  BookOpenCheck,
  CheckCircle2,
  CloudRain,
  Database,
  Leaf,
  Loader2,
  RefreshCw,
  Sprout,
} from "lucide-react";
import { API_BASE_URL, fetchHealth, type HealthResponse } from "./services/api";

interface ModuleSpec {
  key: keyof HealthResponse["models_loaded"];
  title: string;
  phase: string;
  description: string;
  icon: typeof Leaf;
}

const MODULES: ModuleSpec[] = [
  {
    key: "disease_detection",
    title: "Crop Disease Detection",
    phase: "Week 1 · Computer Vision",
    description:
      "Leaf disease classification (MobileNetV3 / EfficientNet-B0) trained on PlantVillage with PlantDoc field evaluation and Grad-CAM.",
    icon: Leaf,
  },
  {
    key: "crop_recommendation",
    title: "Crop Recommendation",
    phase: "Week 1 · Tabular ML",
    description:
      "Soil & climate suitability ranking (Logistic Regression, Random Forest, XGBoost) with SHAP feature importance.",
    icon: Sprout,
  },
  {
    key: "weather_risk_rules",
    title: "Weather & Risk Intelligence",
    phase: "Week 2 · Open-Meteo",
    description:
      "Live weather monitoring and transparent Green / Yellow / Red environmental risk flags using Open-Meteo.",
    icon: CloudRain,
  },
  {
    key: "rag_assistant",
    title: "AI Farming Assistant",
    phase: "Week 3 · RAG / NLP",
    description:
      "Citation-backed retrieval assistant grounded in curated ICAR and TNAU agricultural knowledge.",
    icon: BookOpenCheck,
  },
];

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch (err) {
      setHealth(null);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to reach the FastAPI backend."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHealth();
  }, []);

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <header className="border-b border-stone-200 bg-forest-950 text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest-700">
              <Sprout className="h-5 w-5 text-emerald-100" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">AgriSense AI</h1>
              <p className="text-xs text-emerald-200/80">
                Multimodal Smart Agriculture &amp; Crop Intelligence Platform
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => void loadHealth()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-emerald-700/70 bg-forest-900 px-3.5 py-2 text-sm font-medium text-emerald-100 transition hover:bg-forest-800 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh Status
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        <section className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <h2 className="text-base font-semibold text-stone-900">
                Day 1 System Health Check
              </h2>
              <p className="mt-1 text-sm text-stone-600">
                Live status from <code className="rounded bg-stone-100 px-1.5 py-0.5 text-xs">{API_BASE_URL}/health</code>.
                No fabricated metrics or sample predictions are shown.
              </p>
            </div>

            {loading ? (
              <span className="inline-flex items-center gap-2 rounded-full bg-stone-100 px-3.5 py-1.5 text-sm font-medium text-stone-700">
                <Loader2 className="h-4 w-4 animate-spin" />
                Checking API…
              </span>
            ) : error ? (
              <span className="inline-flex items-center gap-2 rounded-full bg-red-50 px-3.5 py-1.5 text-sm font-medium text-red-700 ring-1 ring-red-200">
                <AlertCircle className="h-4 w-4" />
                Backend Offline
              </span>
            ) : (
              <span className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3.5 py-1.5 text-sm font-medium text-emerald-800 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-4 w-4" />
                API Connected ({health?.status})
              </span>
            )}
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
              <p className="font-medium">Could not connect to FastAPI backend</p>
              <p className="mt-1 text-red-700">{error}</p>
              <p className="mt-2 text-xs text-red-700">
                Start the backend with:{" "}
                <code className="rounded bg-white px-1.5 py-0.5">
                  .venv/bin/uvicorn backend.app.main:app --reload
                </code>
              </p>
            </div>
          )}

          {health && (
            <div className="mt-5 grid gap-4 sm:grid-cols-3">
              <div className="rounded-xl border border-stone-200 bg-stone-50 p-4">
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-stone-500">
                  <Activity className="h-4 w-4 text-forest-700" />
                  API Service
                </div>
                <p className="mt-2 text-lg font-semibold text-stone-900">
                  v{health.version}
                </p>
                <p className="text-xs text-stone-600">Environment: {health.environment}</p>
              </div>

              <div className="rounded-xl border border-stone-200 bg-stone-50 p-4">
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-stone-500">
                  <Database className="h-4 w-4 text-forest-700" />
                  Database
                </div>
                <p className="mt-2 text-lg font-semibold text-stone-900">
                  {health.database_connected ? "Connected" : "Disconnected"}
                </p>
                <p className="text-xs text-stone-600">SQLite (dev) / PostgreSQL (prod)</p>
              </div>

              <div className="rounded-xl border border-stone-200 bg-stone-50 p-4">
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-stone-500">
                  <Leaf className="h-4 w-4 text-forest-700" />
                  Trained Models Loaded
                </div>
                <p className="mt-2 text-lg font-semibold text-stone-900">
                  {Object.values(health.models_loaded).filter(Boolean).length} /{" "}
                  {Object.keys(health.models_loaded).length}
                </p>
                <p className="text-xs text-stone-600">{health.message}</p>
              </div>
            </div>
          )}
        </section>

        <section>
          <h2 className="mb-3 text-base font-semibold text-stone-900">
            Planned Modules (Real Models Not Trained Yet)
          </h2>
          <div className="grid gap-4 md:grid-cols-2">
            {MODULES.map(({ key, title, phase, description, icon: Icon }) => {
              const isLoaded = Boolean(health?.models_loaded[key]);
              return (
                <article
                  key={key}
                  className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest-50 text-forest-800">
                        <Icon className="h-5 w-5" />
                      </div>
                      <div>
                        <h3 className="font-semibold text-stone-900">{title}</h3>
                        <p className="text-xs text-stone-500">{phase}</p>
                      </div>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                        isLoaded
                          ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
                          : "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
                      }`}
                    >
                      {isLoaded ? "Loaded" : "Not Trained"}
                    </span>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-stone-600">
                    {description}
                  </p>
                </article>
              );
            })}
          </div>
        </section>

        <footer className="border-t border-stone-200 pt-4 text-xs text-stone-500">
          Experimental decision-support platform only — not a substitute for certified
          agronomic diagnosis. Open-Meteo weather integration and trained ML pipelines
          will be added in subsequent milestones.
        </footer>
      </main>
    </div>
  );
}
