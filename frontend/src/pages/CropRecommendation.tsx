import { useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, RotateCcw, Sprout } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { recommendCrop } from "../api/crop";
import { parseApiError } from "../api/client";
import { ErrorBanner } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import type { CropRecommendRequest, CropRecommendResponse } from "../types/api";
import { formatPercent, titleCase } from "../utils/format";

interface FieldSpec {
  key: keyof Omit<CropRecommendRequest, "top_k">;
  label: string;
  unit: string;
  min: number;
  max: number;
  step: string;
  placeholder: string;
  help: string;
}

const FIELDS: FieldSpec[] = [
  { key: "N", label: "Nitrogen (N)", unit: "kg/ha", min: 0, max: 300, step: "0.1", placeholder: "e.g. 90", help: "Available soil nitrogen content." },
  { key: "P", label: "Phosphorus (P)", unit: "kg/ha", min: 0, max: 300, step: "0.1", placeholder: "e.g. 42", help: "Available soil phosphorus content." },
  { key: "K", label: "Potassium (K)", unit: "kg/ha", min: 0, max: 350, step: "0.1", placeholder: "e.g. 43", help: "Available soil potassium content." },
  { key: "temperature", label: "Temperature", unit: "°C", min: -10, max: 60, step: "0.1", placeholder: "e.g. 20.8", help: "Average ambient air temperature." },
  { key: "humidity", label: "Humidity", unit: "%", min: 0, max: 100, step: "0.1", placeholder: "e.g. 82", help: "Relative atmospheric humidity." },
  { key: "ph", label: "Soil pH", unit: "pH", min: 0, max: 14, step: "0.1", placeholder: "e.g. 6.5", help: "Soil acidity/alkalinity (0–14 scale)." },
  { key: "rainfall", label: "Rainfall", unit: "mm", min: 0, max: 1000, step: "0.1", placeholder: "e.g. 202.9", help: "Seasonal or expected rainfall." },
];

type FormValues = Record<FieldSpec["key"], string>;

const EMPTY_FORM: FormValues = {
  N: "",
  P: "",
  K: "",
  temperature: "",
  humidity: "",
  ph: "",
  rainfall: "",
};

export default function CropRecommendation() {
  const [values, setValues] = useState<FormValues>(EMPTY_FORM);
  const [topK, setTopK] = useState("3");
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<FieldSpec["key"], string>>>({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [result, setResult] = useState<CropRecommendResponse | null>(null);
  const [submittedInputs, setSubmittedInputs] = useState<CropRecommendRequest | null>(null);

  const handleChange = (key: FieldSpec["key"], raw: string) => {
    setValues((prev) => ({ ...prev, [key]: raw }));
    setFieldErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const validate = (): CropRecommendRequest | null => {
    const errors: Partial<Record<FieldSpec["key"], string>> = {};
    const parsed: Partial<Record<FieldSpec["key"], number>> = {};

    for (const field of FIELDS) {
      const text = values[field.key].trim();
      if (text === "") {
        errors[field.key] = `${field.label} is required.`;
        continue;
      }
      const num = Number(text);
      if (!Number.isFinite(num)) {
        errors[field.key] = "Enter a valid number.";
        continue;
      }
      if (num < field.min || num > field.max) {
        errors[field.key] = `Must be between ${field.min} and ${field.max} ${field.unit}.`;
        continue;
      }
      parsed[field.key] = num;
    }

    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return null;

    const kNum = Math.min(10, Math.max(1, Number(topK) || 3));
    return {
      N: parsed.N!,
      P: parsed.P!,
      K: parsed.K!,
      temperature: parsed.temperature!,
      humidity: parsed.humidity!,
      ph: parsed.ph!,
      rainfall: parsed.rainfall!,
      top_k: kNum,
    };
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setApiError(null);

    const payload = validate();
    if (!payload) return;

    setSubmitting(true);
    try {
      const response = await recommendCrop(payload);
      setResult(response);
      setSubmittedInputs(payload);
    } catch (err) {
      setResult(null);
      setApiError(parseApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = () => {
    setValues(EMPTY_FORM);
    setTopK("3");
    setFieldErrors({});
    setApiError(null);
    setResult(null);
    setSubmittedInputs(null);
  };

  const chartData =
    result?.prediction.top_k.map((c) => ({
      crop: titleCase(c.crop),
      probability: Number((c.confidence * 100).toFixed(2)),
    })) ?? [];

  return (
    <div className="grid gap-6 xl:grid-cols-12">
      {/* Form */}
      <section className="card-surface p-6 xl:col-span-7">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-stone-900">Soil &amp; Climate Inputs</h2>
            <p className="mt-1 text-xs text-stone-500">
              Submits live to <code className="rounded bg-sage-50 px-1 py-0.5">POST /api/v1/crop/recommend</code>.
              Values are validated against backend domain bounds.
            </p>
          </div>
          <StatusBadge tone="green" dot>
            Live Model
          </StatusBadge>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-5 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            {FIELDS.map((field) => {
              const errMsg = fieldErrors[field.key];
              return (
                <div key={field.key}>
                  <label
                    htmlFor={`crop-${field.key}`}
                    className="mb-1 flex items-center justify-between text-sm font-medium text-stone-800"
                  >
                    <span>{field.label}</span>
                    <span className="text-xs font-normal text-stone-500">
                      {field.unit} ({field.min}–{field.max})
                    </span>
                  </label>
                  <input
                    id={`crop-${field.key}`}
                    type="number"
                    inputMode="decimal"
                    step={field.step}
                    value={values[field.key]}
                    onChange={(e) => handleChange(field.key, e.target.value)}
                    placeholder={field.placeholder}
                    className={`w-full rounded-xl border bg-white px-3.5 py-2.5 text-sm text-stone-900 outline-none transition focus:ring-2 ${
                      errMsg
                        ? "border-red-300 focus:border-red-400 focus:ring-red-100"
                        : "border-[#d4e1d9] focus:border-forest-600 focus:ring-emerald-100"
                    }`}
                  />
                  {errMsg ? (
                    <p className="mt-1 flex items-center gap-1 text-xs text-red-600">
                      <AlertCircle className="h-3.5 w-3.5" /> {errMsg}
                    </p>
                  ) : (
                    <p className="mt-1 text-xs text-stone-500">{field.help}</p>
                  )}
                </div>
              );
            })}

            <div>
              <label
                htmlFor="crop-top-k"
                className="mb-1 flex items-center justify-between text-sm font-medium text-stone-800"
              >
                <span>Top Alternatives</span>
                <span className="text-xs font-normal text-stone-500">1–10</span>
              </label>
              <select
                id="crop-top-k"
                value={topK}
                onChange={(e) => setTopK(e.target.value)}
                className="w-full rounded-xl border border-[#d4e1d9] bg-white px-3.5 py-2.5 text-sm text-stone-900 outline-none focus:border-forest-600 focus:ring-2 focus:ring-emerald-100"
              >
                {[3, 5, 8, 10].map((k) => (
                  <option key={k} value={String(k)}>
                    Top {k} ranked crops
                  </option>
                ))}
              </select>
              <p className="mt-1 text-xs text-stone-500">
                Number of candidate crops returned with probabilities.
              </p>
            </div>
          </div>

          {apiError && (
            <ErrorBanner title="Recommendation request failed" message={apiError} />
          )}

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-forest-800 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-forest-900 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Running Model…
                </>
              ) : (
                <>
                  <Sprout className="h-4 w-4" />
                  Get Recommendation
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleReset}
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl border border-[#d4e1d9] bg-white px-4 py-2.5 text-sm font-medium text-stone-700 transition hover:bg-sage-50 disabled:opacity-60"
            >
              <RotateCcw className="h-4 w-4" />
              Clear / Reset
            </button>
          </div>
        </form>
      </section>

      {/* Output panel */}
      <section className="space-y-5 xl:col-span-5">
        {!result ? (
          <div className="card-surface p-6 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-50 text-forest-700">
              <Sprout className="h-6 w-6" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-stone-900">
              Awaiting Soil &amp; Climate Inputs
            </h3>
            <p className="mt-1.5 text-sm text-stone-600">
              Enter your measurements and click <strong>Get Recommendation</strong> to run the
              real trained Random Forest model and save the result to history.
            </p>
          </div>
        ) : (
          <>
            <div className="card-surface overflow-hidden">
              <div className="bg-forest-950 px-6 py-5 text-white">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-200">
                    <CheckCircle2 className="h-4 w-4" />
                    Recommended Crop
                  </span>
                  {result.prediction_id && (
                    <span className="rounded-full bg-forest-800 px-2.5 py-0.5 text-[11px] text-emerald-100">
                      Saved ID #{result.prediction_id}
                    </span>
                  )}
                </div>
                <p className="mt-2 text-3xl font-semibold tracking-tight">
                  {titleCase(result.prediction.recommended_crop)}
                </p>
                <div className="mt-3 flex flex-wrap gap-3 text-xs text-emerald-100/85">
                  <span>Confidence: {formatPercent(result.prediction.confidence, 2)}</span>
                  <span>Model: {result.prediction.model_name}</span>
                  <span>Version: {result.prediction.model_version}</span>
                  <span>Latency: {result.prediction.inference_time_ms.toFixed(2)} ms</span>
                </div>
              </div>

              <div className="p-5">
                <h3 className="text-sm font-semibold text-stone-900">
                  Top {result.prediction.top_k.length} Model Probabilities
                </h3>
                <div className="mt-3 h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={chartData}
                      layout="vertical"
                      margin={{ top: 4, right: 18, left: 16, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e8efe9" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[0, 100]}
                        tickFormatter={(v) => `${v}%`}
                        tick={{ fontSize: 11, fill: "#526058" }}
                      />
                      <YAxis
                        type="category"
                        dataKey="crop"
                        width={92}
                        tick={{ fontSize: 12, fill: "#283630" }}
                      />
                      <Tooltip
                        formatter={(val) => [`${String(val)}%`, "Probability"]}
                        contentStyle={{
                          borderRadius: "0.75rem",
                          border: "1px solid #d7e4dc",
                          fontSize: "12px",
                        }}
                      />
                      <Bar dataKey="probability" fill="#216345" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
                  {result.disclaimer}
                </p>
              </div>
            </div>

            {submittedInputs && (
              <div className="card-surface p-5">
                <h3 className="text-sm font-semibold text-stone-900">Submitted Input Summary</h3>
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-xs sm:grid-cols-3">
                  {FIELDS.map((f) => (
                    <div key={f.key} className="rounded-lg bg-sage-50/80 px-2.5 py-2">
                      <dt className="text-stone-500">{f.label}</dt>
                      <dd className="mt-0.5 font-semibold text-stone-900">
                        {submittedInputs[f.key]} {f.unit}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
