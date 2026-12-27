import axios, { AxiosError } from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.toString().trim() || "http://127.0.0.1:8000";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
});

export interface ApiErrorInfo {
  status: number | null;
  message: string;
  isUnavailable: boolean;
}

export function parseApiError(error: unknown): ApiErrorInfo {
  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<{ detail?: unknown; error?: string }>;
    if (!axiosErr.response) {
      return {
        status: null,
        message: `Cannot reach backend at ${API_BASE_URL}. Ensure FastAPI is running.`,
        isUnavailable: true,
      };
    }

    const status = axiosErr.response.status;
    const rawDetail = axiosErr.response.data?.detail;
    let detailText: string | null = null;

    if (typeof rawDetail === "string") {
      detailText = rawDetail;
    } else if (Array.isArray(rawDetail)) {
      detailText = rawDetail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            const loc = Array.isArray((item as { loc?: unknown[] }).loc)
              ? (item as { loc: unknown[] }).loc.slice(1).join(".")
              : "input";
            return `${loc}: ${String((item as { msg: unknown }).msg)}`;
          }
          return String(item);
        })
        .join(" | ");
    }

    const fallbackByStatus: Record<number, string> = {
      400: "Invalid request or corrupted file.",
      413: "Uploaded image exceeds the maximum size limit.",
      415: "Unsupported file format. Please upload a JPEG or PNG image.",
      422: "One or more input values are outside valid bounds.",
      503: "This AI model is currently unavailable on the backend.",
      500: "The backend encountered an unexpected server error.",
    };

    return {
      status,
      message: detailText || fallbackByStatus[status] || `Request failed (HTTP ${status}).`,
      isUnavailable: status === 503,
    };
  }

  return {
    status: null,
    message: error instanceof Error ? error.message : "An unexpected error occurred.",
    isUnavailable: false,
  };
}
