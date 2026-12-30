import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getModelsMetrics } from "../api/models";
import { parseApiError } from "../api/client";
import { ErrorBanner, LoadingState } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import type { ModelsMetricsResponse } from "../types/api";
import { formatScore, titleCase } from "../utils/format";

export default function ModelPerformance() {
  const [data, setData] = useState<ModelsMetricsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMetrics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await getModelsMetrics();
      setData(resp);
    } catch (err) {
      setData(null);
      setError(parseApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadMetrics();
  }, [loadMetrics]);

  if (loading) return <LoadingState label="Loading real evaluation metrics…" />;
  if (error) {
    return (
      <ErrorBanner
        title="Could not load model metrics"
        message={error}
        onRetry={() => void loadMetrics()}
      />
    );
  }

  const summary = data?.crop_recommendation.summary;
  const heldOut = data?.crop_recommendation.selected_held_out_test;
  const candidates = summary ? Object.values(summary.candidates) : [];

  const comparisonChart = candidates.map((c) => ({
    model: titleCase(c.model_name),
    trainCV: Number((c.cv_5fold_train.f1_macro_mean * 100).toFixed(2)),
    valAcc: Number((c.validation_metrics.accuracy * 100).toFixed(2)),
    valF1: Number((c.validation_metrics.f1_macro * 100).toFixed(2)),
  }));

  const cm = heldOut?.held_out_test_metrics.confusion_matrix ?? [];
  const classNames = heldOut?.class_names ?? [];
  const maxCmVal = cm.reduce((m, row) => Math.max(m, ...row), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <p className="text-sm text-stone-600">
          Metrics loaded live from <code className="rounded bg-sage-50 px-1 py-0.5 text-xs">GET /api/v1/models/metrics</code>.
          Train CV, Validation, and Held-Out Test metrics are shown separately.
        </p>
        <button
          type="button"
          onClick={() => void loadMetrics()}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-[#cfe0d6] bg-white px-3.5 py-2 text-xs font-medium text-forest-800 hover:bg-sage-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {/* Crop Recommendation Section */}
      {summary ? (
        <>
          <section className="card-surface p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-stone-900">
                  Crop Recommendation — Held-Out Test Set ({titleCase(summary.selected_model_name)})
                </h2>
                <p className="text-xs text-stone-500">
                  Splits: {summary.dataset_splits.train_rows} train / {summary.dataset_splits.val_rows} val /{" "}
                  {summary.dataset_splits.test_rows} test · Evaluated once after validation selection
                </p>
              </div>
              <StatusBadge tone="green">Selected Model</StatusBadge>
            </div>

            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {[
                { label: "Test Accuracy", val: summary.selected_held_out_test.accuracy },
                { label: "Precision (Macro)", val: summary.selected_held_out_test.precision_macro },
                { label: "Recall (Macro)", val: summary.selected_held_out_test.recall_macro },
                { label: "Macro F1", val: summary.selected_held_out_test.f1_macro },
                { label: "Weighted F1", val: summary.selected_held_out_test.f1_weighted },
              ].map((m) => (
                <div key={m.label} className="rounded-xl border border-[#e3eae5] bg-sage-50/70 p-4">
                  <p className="text-xs font-medium text-stone-500">{m.label}</p>
                  <p className="mt-1.5 text-2xl font-semibold text-forest-900">
                    {formatScore(m.val, 4)}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* Candidate comparison chart + table */}
          <section className="grid gap-6 lg:grid-cols-12">
            <div className="card-surface p-6 lg:col-span-5">
              <h3 className="text-base font-semibold text-stone-900">Model Comparison Chart</h3>
              <p className="text-xs text-stone-500">5-Fold Train CV vs. Validation scores (%)</p>
              <div className="mt-4 h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={comparisonChart} margin={{ top: 8, right: 8, left: -12, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" vertical={false} />
                    <XAxis dataKey="model" tick={{ fontSize: 12, fill: "#526058" }} />
                    <YAxis domain={[90, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11, fill: "#526058" }} />
                    <Tooltip formatter={(val) => `${String(val)}%`} />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="trainCV" name="5-Fold Train CV F1" fill="#68a688" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="valAcc" name="Val Accuracy" fill="#216345" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="valF1" name="Val Macro F1" fill="#0c2419" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface p-6 lg:col-span-7">
              <h3 className="text-base font-semibold text-stone-900">
                Candidate Models (Train CV &amp; Validation)
              </h3>
              <p className="text-xs text-stone-500">
                Selection rule: {summary.selection_criterion}
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full divide-y divide-[#e8efe9] text-sm">
                  <thead>
                    <tr className="text-left text-xs font-semibold uppercase tracking-wide text-stone-500">
                      <th className="py-2 pr-3">Model</th>
                      <th className="py-2 pr-3">Train CV F1</th>
                      <th className="py-2 pr-3">Val Acc</th>
                      <th className="py-2 pr-3">Val Macro F1</th>
                      <th className="py-2 pr-3">Latency</th>
                      <th className="py-2">Size</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#f0f4f1]">
                    {candidates.map((c) => {
                      const isWinner = c.model_name === summary.selected_model_name;
                      return (
                        <tr key={c.model_name}>
                          <td className="py-3 pr-3 font-medium text-stone-900">
                            {titleCase(c.model_name)}{" "}
                            {isWinner && (
                              <StatusBadge tone="green" className="ml-1">
                                Winner
                              </StatusBadge>
                            )}
                          </td>
                          <td className="py-3 pr-3 font-mono text-xs text-stone-700">
                            {formatScore(c.cv_5fold_train.f1_macro_mean, 4)} ±{" "}
                            {formatScore(c.cv_5fold_train.f1_macro_std, 4)}
                          </td>
                          <td className="py-3 pr-3 font-mono text-xs">
                            {formatScore(c.validation_metrics.accuracy, 4)}
                          </td>
                          <td className="py-3 pr-3 font-mono text-xs font-semibold text-forest-800">
                            {formatScore(c.validation_metrics.f1_macro, 4)}
                          </td>
                          <td className="py-3 pr-3 font-mono text-xs text-stone-600">
                            {c.inference_ms_per_sample.toFixed(4)} ms
                          </td>
                          <td className="py-3 font-mono text-xs text-stone-600">
                            {c.model_size_kb.toFixed(1)} KB
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {heldOut?.limitations && (
                <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <p className="font-semibold">Dataset &amp; Evaluation Caveats</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {heldOut.limitations.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </section>

          {/* Held-out test confusion matrix */}
          {cm.length > 0 && classNames.length === cm.length && (
            <section className="card-surface p-6">
              <h3 className="text-base font-semibold text-stone-900">
                Held-Out Test Confusion Matrix ({classNames.length} × {classNames.length})
              </h3>
              <p className="text-xs text-stone-500">
                Rows = true crop class, columns = predicted crop class. Rendered directly from real
                test evaluation JSON.
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="border-collapse text-[10px]">
                  <thead>
                    <tr>
                      <th className="p-1 text-left text-stone-500">True \ Pred</th>
                      {classNames.map((name) => (
                        <th
                          key={name}
                          className="max-w-[36px] truncate p-1 text-center font-medium text-stone-500"
                          title={name}
                        >
                          {name.slice(0, 4)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {cm.map((row, i) => (
                      <tr key={classNames[i]}>
                        <th className="whitespace-nowrap pr-2 text-left font-medium text-stone-700">
                          {classNames[i]}
                        </th>
                        {row.map((val, j) => {
                          const intensity = val / maxCmVal;
                          const bg =
                            val === 0
                              ? "#f7faf8"
                              : `rgba(33, 99, 69, ${Math.min(1, 0.2 + intensity * 0.8).toFixed(2)})`;
                          return (
                            <td
                              key={`${i}-${j}`}
                              style={{ backgroundColor: bg }}
                              className={`h-6 w-7 border border-white text-center font-mono ${
                                intensity > 0.5 ? "text-white font-semibold" : "text-stone-700"
                              }`}
                              title={`True: ${classNames[i]}, Pred: ${classNames[j]} = ${val}`}
                            >
                              {val > 0 ? val : ""}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      ) : (
        <ErrorBanner
          tone="warning"
          title="Crop recommendation metrics unavailable"
          message="No real crop training summary JSON was found on the backend."
        />
      )}

      {/* Disease detection metrics status */}
      <section className="card-surface p-6">
        {data?.disease_detection.available &&
        typeof data.disease_detection.reports["mobilenet_v3_small_evaluation_metrics"] === "object" &&
        data.disease_detection.reports["mobilenet_v3_small_evaluation_metrics"] !== null ? (
          (() => {
            const d = data.disease_detection.reports["mobilenet_v3_small_evaluation_metrics"] as Record<string, unknown>;
            const num = (k: string) => (typeof d[k] === "number" ? (d[k] as number) : null);
            return (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-base font-semibold text-stone-900">
                      Disease Detection — Held-Out Test Set ({String(d.arch ?? "mobilenet_v3_small")})
                    </h3>
                    <p className="text-xs text-stone-500">
                      Version: {String(d.model_version ?? "disease_v1")} · Test samples:{" "}
                      {String(d.test_samples ?? "—")} · Size: {String(d.model_size_mb ?? "—")} MB ·
                      Inference: {String(d.inference_ms_per_image ?? "—")} ms/image ({String(d.device_used ?? "cuda")})
                    </p>
                  </div>
                  <StatusBadge tone="green">Real Trained Model</StatusBadge>
                </div>

                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  {[
                    { label: "Test Accuracy", val: num("accuracy") },
                    { label: "Precision (Macro)", val: num("precision_macro") },
                    { label: "Recall (Macro)", val: num("recall_macro") },
                    { label: "Macro F1", val: num("f1_macro") },
                    { label: "Weighted F1", val: num("f1_weighted") },
                  ].map((m) => (
                    <div key={m.label} className="rounded-xl border border-[#e3eae5] bg-sage-50/70 p-4">
                      <p className="text-xs font-medium text-stone-500">{m.label}</p>
                      <p className="mt-1.5 text-2xl font-semibold text-forest-900">
                        {formatScore(m.val, 4)}
                      </p>
                    </div>
                  ))}
                </div>

                {typeof d.note === "string" && (
                  <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    {d.note}
                  </p>
                )}
              </div>
            );
          })()
        ) : (
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            <div>
              <h3 className="text-base font-semibold text-stone-900">
                Disease Detection Evaluation Metrics
              </h3>
              <p className="mt-1 text-sm text-stone-600">
                {data?.disease_detection.note ||
                  "No real disease detection metrics exist yet. Train the PlantVillage CNN on Google Colab and save evaluation JSONs into evaluation/disease_metrics/."}
              </p>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
