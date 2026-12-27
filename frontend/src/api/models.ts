import { apiClient } from "./client";
import type { ModelsMetricsResponse, ModelsStatusResponse } from "../types/api";

export async function getModelsStatus(): Promise<ModelsStatusResponse> {
  const { data } = await apiClient.get<ModelsStatusResponse>("/api/v1/models/status");
  return data;
}

export async function getModelsMetrics(): Promise<ModelsMetricsResponse> {
  const { data } = await apiClient.get<ModelsMetricsResponse>("/api/v1/models/metrics");
  return data;
}
