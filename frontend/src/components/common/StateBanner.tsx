import { AlertCircle, AlertTriangle, Inbox, Loader2 } from "lucide-react";

interface LoadingStateProps {
  label?: string;
}

export function LoadingState({ label = "Loading live data from backend…" }: LoadingStateProps) {
  return (
    <div className="card-surface flex items-center justify-center gap-3 px-6 py-12 text-sm text-stone-600">
      <Loader2 className="h-5 w-5 animate-spin text-forest-700" />
      <span>{label}</span>
    </div>
  );
}

interface ErrorBannerProps {
  title: string;
  message: string;
  onRetry?: () => void;
  tone?: "error" | "warning";
}

export function ErrorBanner({
  title,
  message,
  onRetry,
  tone = "error",
}: ErrorBannerProps) {
  const isWarn = tone === "warning";
  return (
    <div
      className={`rounded-2xl border p-4 text-sm ${
        isWarn
          ? "border-amber-200 bg-amber-50/90 text-amber-950"
          : "border-red-200 bg-red-50/90 text-red-950"
      }`}
    >
      <div className="flex items-start gap-3">
        {isWarn ? (
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
        ) : (
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
        )}
        <div className="min-w-0 flex-1">
          <p className="font-semibold">{title}</p>
          <p className={`mt-1 break-words ${isWarn ? "text-amber-900/90" : "text-red-800"}`}>
            {message}
          </p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className={`mt-3 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                isWarn
                  ? "bg-amber-600 text-white hover:bg-amber-700"
                  : "bg-red-600 text-white hover:bg-red-700"
              }`}
            >
              Retry
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="card-surface flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-50 text-forest-700">
        <Inbox className="h-6 w-6" />
      </div>
      <h3 className="mt-4 text-sm font-semibold text-stone-900">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-stone-600">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
