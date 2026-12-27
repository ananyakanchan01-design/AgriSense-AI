import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.toString().trim() || "http://127.0.0.1:8000";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 8000,
});

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_connected: boolean;
  models_loaded: {
    disease_detection: boolean;
    crop_recommendation: boolean;
    weather_risk_rules: boolean;
    rag_assistant: boolean;
  };
  message: string;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/health");
  return data;
}

export { API_BASE_URL };
