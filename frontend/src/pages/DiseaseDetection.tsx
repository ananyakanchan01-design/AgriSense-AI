import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Eye,
  ImageUp,
  Leaf,
  Loader2,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { explainDisease, predictDisease } from "../api/disease";
import { getModelsStatus } from "../api/models";
import { parseApiError } from "../api/client";
import { ErrorBanner } from "../components/common/StateBanner";
import { StatusBadge } from "../components/common/StatusBadge";
import type {
  DiseaseExplainResponse,
  DiseasePredictResponse,
  ModelStatusEntry,
} from "../types/api";
import { formatPercent, titleCase } from "../utils/format";

const ALLOWED_TYPES = new Set(["image/jpeg", "image/jpg", "image/png"]);
const MAX_BYTES = 10 * 1024 * 1024;

export default function DiseaseDetection() {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusEntry | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [explaining, setExplaining] = useState(false);
  const [apiError, setApiError] = useState<{ message: string; isUnavailable: boolean } | null>(null);
  const [prediction, setPrediction] = useState<DiseasePredictResponse | null>(null);
  const [explanation, setExplanation] = useState<DiseaseExplainResponse | null>(null);

  const loadStatus = useCallback(async () => {
    setStatusLoading(true);
    try {
      const resp = await getModelsStatus();
      setModelStatus(resp.models.disease_detection);
    } catch {
      setModelStatus(null);
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const selectFile = (candidate: File | null) => {
    setValidationError(null);
    setApiError(null);
    setPrediction(null);
    setExplanation(null);

    if (!candidate) return;
    if (!ALLOWED_TYPES.has(candidate.type.toLowerCase())) {
      setValidationError("Unsupported format. Please upload a valid JPEG or PNG leaf image.");
      return;
    }
    if (candidate.size === 0) {
      setValidationError("Selected file is empty.");
      return;
    }
    if (candidate.size > MAX_BYTES) {
      setValidationError("Image exceeds the 10 MB upload limit.");
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(candidate);
    setPreviewUrl(URL.createObjectURL(candidate));
  };

  const clearFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl(null);
    setValidationError(null);
    setApiError(null);
    setPrediction(null);
    setExplanation(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  const handlePredict = async () => {
    if (!file || submitting) return;
    setSubmitting(true);
    setApiError(null);
    setPrediction(null);
    try {
      const resp = await predictDisease(file, 3);
      setPrediction(resp);
    } catch (err) {
      const parsed = parseApiError(err);
      setApiError({ message: parsed.message, isUnavailable: parsed.isUnavailable });
    } finally {
      setSubmitting(false);
    }
  };

  const handleExplain = async () => {
    if (!file || explaining) return;
    setExplaining(true);
    setApiError(null);
    setExplanation(null);
    try {
      const resp = await explainDisease(file);
      setExplanation(resp);
    } catch (err) {
      const parsed = parseApiError(err);
      setApiError({ message: parsed.message, isUnavailable: parsed.isUnavailable });
    } finally {
      setExplaining(false);
    }
  };

  const isModelReady = Boolean(modelStatus?.available);

  return (
    <div className="space-y-6">
      {/* Honest availability status banner */}
      {!statusLoading && !isModelReady && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-950">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-semibold">Disease Detection Model Not Ready (HTTP 503)</p>
                  <StatusBadge tone="amber">Awaiting Checkpoint</StatusBadge>
                </div>
                <p className="mt-1.5 leading-relaxed text-amber-900">
                  The PlantVillage CNN checkpoint and PyTorch runtime are not installed in this
                  local backend yet. No fake disease predictions or fabricated Grad-CAM heatmaps
                  are displayed. Once a real checkpoint is trained (e.g., on Google Colab GPU) and
                  loaded in the backend, this page will automatically render real predictions and
                  Grad-CAM overlays.
                </p>
                {modelStatus?.error && (
                  <p className="mt-2 rounded-lg bg-white/80 px-3 py-2 font-mono text-xs text-amber-900">
                    Backend status: {modelStatus.error}
                  </p>
                )}
              </div>
            </div>
            <button
              type="button"
              onClick={() => void loadStatus()}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-xl border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Re-check
            </button>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Upload panel */}
        <section className="card-surface p-6 lg:col-span-6">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-stone-900">Upload Leaf Image</h2>
              <p className="text-xs text-stone-500">JPEG or PNG · max 10 MB</p>
            </div>
            <StatusBadge tone={isModelReady ? "green" : "amber"} dot>
              {statusLoading ? "Checking…" : isModelReady ? "Model Ready" : "Model Pending"}
            </StatusBadge>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              selectFile(e.dataTransfer.files?.[0] ?? null);
            }}
            className={`mt-5 rounded-2xl border-2 border-dashed p-6 text-center transition ${
              dragging
                ? "border-forest-600 bg-sage-50"
                : "border-[#cfded5] bg-sage-50/40 hover:border-forest-500"
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              accept="image/jpeg,image/png"
              onChange={(e) => selectFile(e.target.files?.[0] ?? null)}
              className="hidden"
            />

            {!previewUrl ? (
              <div className="py-6">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-forest-700 shadow-sm">
                  <ImageUp className="h-6 w-6" />
                </div>
                <p className="mt-3 text-sm font-medium text-stone-800">
                  Drag and drop a crop leaf image here
                </p>
                <p className="mt-1 text-xs text-stone-500">or select a JPEG / PNG file</p>
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className="mt-4 rounded-xl bg-forest-800 px-4 py-2 text-sm font-medium text-white hover:bg-forest-900"
                >
                  Choose Image
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <img
                  src={previewUrl}
                  alt="Selected crop leaf preview"
                  className="mx-auto max-h-64 rounded-xl object-contain shadow-sm"
                />
                <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-stone-600">
                  <span className="font-medium text-stone-800">{file?.name}</span>
                  <span>·</span>
                  <span>{file ? `${(file.size / 1024).toFixed(1)} KB` : ""}</span>
                </div>
              </div>
            )}
          </div>

          {validationError && (
            <div className="mt-4">
              <ErrorBanner title="Invalid image" message={validationError} />
            </div>
          )}

          <div className="mt-5 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => void handlePredict()}
              disabled={!file || submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-forest-800 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-forest-900 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Leaf className="h-4 w-4" />}
              Run Disease Prediction
            </button>

            <button
              type="button"
              onClick={() => void handleExplain()}
              disabled={!file || explaining}
              className="inline-flex items-center gap-2 rounded-xl border border-[#cfe0d6] bg-white px-4 py-2.5 text-sm font-medium text-forest-800 transition hover:bg-sage-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {explaining ? <Loader2 className="h-4 w-4 animate-spin" /> : <Eye className="h-4 w-4" />}
              Generate Grad-CAM
            </button>

            {file && (
              <button
                type="button"
                onClick={clearFile}
                className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm font-medium text-stone-600 hover:bg-stone-50"
              >
                <Trash2 className="h-4 w-4" />
                Clear
              </button>
            )}
          </div>
        </section>

        {/* Results panel */}
        <section className="space-y-5 lg:col-span-6">
          {apiError && (
            <ErrorBanner
              tone={apiError.isUnavailable ? "warning" : "error"}
              title={apiError.isUnavailable ? "Model unavailable (HTTP 503)" : "Request failed"}
              message={apiError.message}
              onRetry={() => void handlePredict()}
            />
          )}

          {!prediction && !explanation && !apiError && (
            <div className="card-surface p-6 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-sage-50 text-forest-700">
                <Leaf className="h-6 w-6" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-stone-900">
                Ready for Backend Integration
              </h3>
              <p className="mt-1.5 text-sm text-stone-600">
                Uploading an image calls the real FastAPI endpoints{" "}
                <code className="rounded bg-sage-50 px-1 py-0.5 text-xs">/api/v1/disease/predict</code>{" "}
                and{" "}
                <code className="rounded bg-sage-50 px-1 py-0.5 text-xs">/api/v1/disease/explain</code>.
                Until the PlantVillage checkpoint is trained and loaded, the backend honestly
                returns HTTP 503.
              </p>
            </div>
          )}

          {prediction && (
            <div className="card-surface p-6">
              <h3 className="text-sm font-semibold text-stone-500 uppercase tracking-wide">
                Disease Classification Result
              </h3>
              <p className="mt-2 text-2xl font-semibold text-stone-900">
                {titleCase(prediction.prediction.class_name)}
              </p>
              <div className="mt-2 flex flex-wrap gap-3 text-xs text-stone-600">
                <span>Confidence: {formatPercent(prediction.prediction.confidence, 2)}</span>
                <span>Model: {prediction.prediction.model_name}</span>
                {prediction.prediction.gradcam_target_layer && (
                  <span>Grad-CAM Layer: {prediction.prediction.gradcam_target_layer}</span>
                )}
              </div>

              {prediction.prediction.top_k.length > 0 && (
                <ul className="mt-4 space-y-2">
                  {prediction.prediction.top_k.map((c) => (
                    <li
                      key={c.class_id}
                      className="flex items-center justify-between rounded-xl bg-sage-50 px-3 py-2 text-sm"
                    >
                      <span>{titleCase(c.class_name)}</span>
                      <span className="font-medium text-forest-800">
                        {formatPercent(c.confidence, 2)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}

              <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                {prediction.disclaimer}
              </p>
            </div>
          )}

          {explanation && (
            <div className="card-surface p-6">
              <h3 className="text-sm font-semibold text-stone-900">
                Grad-CAM Explanation ({explanation.target_layer})
              </h3>
              <img
                src={`data:${explanation.image_mime_type};base64,${explanation.heatmap_image_base64}`}
                alt="Grad-CAM attention overlay"
                className="mt-3 max-h-72 w-full rounded-xl object-contain"
              />
              <p className="mt-3 text-xs text-stone-600">{explanation.limitations}</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
