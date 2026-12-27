import { useCallback, useEffect, useState } from "react";
import { Info, RefreshCw } from "lucide-react";
import { getPredictionHistory } from "../api/predictions";
import { parseApiError } from "../api/client";
import { EmptyState, ErrorBanner, LoadingState } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import type { PredictionHistoryItem } from "../types/api";
import { formatPercent, formatTimestamp, titleCase } from "../utils/format";

const PAGE_SIZE = 10;

export default function PredictionHistory() {
  const [items, setItems] = useState<PredictionHistoryItem[]>([]);
  const [moduleFilter, setModuleFilter] = useState<string>("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await getPredictionHistory({
        module: moduleFilter || undefined,
        limit: 200,
      });
      setItems(resp.items);
      setPage(1);
    } catch (err) {
      setItems([]);
      setError(parseApiError(err).message);
    } finally {
      setLoading(false);
    }
  }, [moduleFilter]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const totalPages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const pagedItems = items.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-3 rounded-2xl border border-sky-200 bg-sky-50/80 p-4 text-xs text-sky-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
        <p>
          <strong>Development notice:</strong> Authentication and per-user data ownership are
          planned for Day 7. Records shown here are non-personal local development prediction logs
          persisted in SQLAlchemy.
        </p>
      </div>

      <div className="card-surface p-5">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="history-module" className="text-xs font-medium text-stone-600">
              Module:
            </label>
            <select
              id="history-module"
              value={moduleFilter}
              onChange={(e) => setModuleFilter(e.target.value)}
              className="rounded-xl border border-[#d4e1d9] bg-white px-3 py-1.5 text-sm text-stone-800 outline-none focus:border-forest-600"
            >
              <option value="">All modules</option>
              <option value="crop_recommendation">Crop Recommendation</option>
              <option value="disease_detection">Disease Detection</option>
            </select>
            <span className="text-xs text-stone-500">
              {items.length} record{items.length === 1 ? "" : "s"}
            </span>
          </div>

          <button
            type="button"
            onClick={() => void loadHistory()}
            disabled={loading}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-[#cfe0d6] bg-white px-3 py-1.5 text-xs font-medium text-forest-800 hover:bg-sage-50 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <LoadingState label="Loading persisted prediction history…" />
      ) : error ? (
        <ErrorBanner
          title="Could not load prediction history"
          message={error}
          onRetry={() => void loadHistory()}
        />
      ) : items.length === 0 ? (
        <EmptyState
          title="No prediction records found"
          description="Run a crop recommendation to persist real prediction entries in the backend database."
        />
      ) : (
        <div className="card-surface overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#e8efe9] text-sm">
              <thead className="bg-sage-50/70">
                <tr className="text-left text-xs font-semibold uppercase tracking-wide text-stone-600">
                  <th className="px-5 py-3">ID</th>
                  <th className="px-5 py-3">Prediction</th>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Confidence</th>
                  <th className="px-5 py-3">Model</th>
                  <th className="px-5 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#f0f4f1] bg-white">
                {pagedItems.map((item) => (
                  <tr key={item.id} className="hover:bg-sage-50/40">
                    <td className="px-5 py-3 font-mono text-xs text-stone-500">#{item.id}</td>
                    <td className="px-5 py-3 font-medium text-stone-900">
                      {titleCase(item.predicted_label)}
                    </td>
                    <td className="px-5 py-3 text-stone-600">{titleCase(item.module)}</td>
                    <td className="px-5 py-3">
                      <StatusBadge tone="green">{formatPercent(item.confidence, 2)}</StatusBadge>
                    </td>
                    <td className="px-5 py-3 text-xs text-stone-600">
                      {item.model_name} ({item.model_version})
                    </td>
                    <td className="px-5 py-3 text-xs text-stone-500">
                      {formatTimestamp(item.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between border-t border-[#e8efe9] bg-sage-50/40 px-5 py-3 text-xs text-stone-600">
              <span>
                Page {page} of {totalPages}
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="rounded-lg border border-[#cfe0d6] bg-white px-3 py-1 font-medium text-stone-700 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-lg border border-[#cfe0d6] bg-white px-3 py-1 font-medium text-stone-700 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
