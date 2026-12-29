import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import type { AgriculturalRiskAlert, RiskSeverity } from "../../types/weather";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

interface WeatherAlertsPanelProps {
  alerts: AgriculturalRiskAlert[];
  overallSeverity: RiskSeverity;
  ruleVersion: string;
  disclaimer: string;
}

const SEVERITY_TONE: Record<RiskSeverity, BadgeTone> = {
  low: "green",
  moderate: "amber",
  high: "red",
};

const CARD_BORDER: Record<RiskSeverity, string> = {
  low: "border-emerald-200 bg-emerald-50/60",
  moderate: "border-amber-200 bg-amber-50/70",
  high: "border-red-200 bg-red-50/70",
};

export function WeatherAlertsPanel({
  alerts,
  overallSeverity,
  ruleVersion,
  disclaimer,
}: WeatherAlertsPanelProps) {
  return (
    <section className="card-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-stone-900">
            Agricultural Weather Risk Alerts
          </h2>
          <p className="text-xs text-stone-500">
            Rule engine: <code className="rounded bg-sage-50 px-1 py-0.5">{ruleVersion}</code>{" "}
            (preliminary thresholds, not a trained ML model)
          </p>
        </div>
        <StatusBadge tone={SEVERITY_TONE[overallSeverity]} dot>
          Overall: {overallSeverity.toUpperCase()}
        </StatusBadge>
      </div>

      {alerts.length === 0 ? (
        <div className="mt-4 flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-sm text-emerald-950">
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
          <div>
            <p className="font-semibold">No preliminary weather hazards triggered</p>
            <p className="mt-1 text-xs text-emerald-900/90">
              Current and 7-day forecast measurements fall within configured general thresholds.
            </p>
          </div>
        </div>
      ) : (
        <div className="mt-4 space-y-3">
          {alerts.map((alert) => (
            <article
              key={`${alert.rule_id}-${alert.period}`}
              className={`rounded-xl border p-4 text-sm ${CARD_BORDER[alert.severity]}`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  {alert.severity === "high" ? (
                    <ShieldAlert className="h-4 w-4 text-red-600" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                  )}
                  <h3 className="font-semibold text-stone-900">{alert.category}</h3>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-stone-600">{alert.period}</span>
                  <StatusBadge tone={SEVERITY_TONE[alert.severity]}>
                    {alert.severity.toUpperCase()}
                  </StatusBadge>
                </div>
              </div>

              <p className="mt-2 text-xs leading-relaxed text-stone-800">{alert.explanation}</p>
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-stone-700">
                <span>
                  <strong>Trigger:</strong> {alert.measurement_name} = {alert.measured_value}{" "}
                  {alert.measurement_unit}
                </span>
                <span>
                  <strong>Threshold:</strong> {alert.threshold_description}
                </span>
                <span className="font-mono text-stone-500">{alert.rule_id}</span>
              </div>
              <p className="mt-2 rounded-lg bg-white/75 px-3 py-2 text-xs text-stone-800">
                <strong>Precaution:</strong> {alert.precaution}
              </p>
            </article>
          ))}
        </div>
      )}

      <p className="mt-4 rounded-xl border border-[#e3eae5] bg-sage-50/70 p-3 text-xs text-stone-600">
        {disclaimer}
      </p>
    </section>
  );
}
