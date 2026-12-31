import { apiClient } from "./client";
import type { DashboardSummaryResponse } from "../types/dashboard";

export async function getDashboardSummary(params?: {
  latitude?: number;
  longitude?: number;
  history_limit?: number;
  signal?: AbortSignal;
}): Promise<DashboardSummaryResponse> {
  const query: Record<string, number> = {};
  if (params?.latitude !== undefined && params?.longitude !== undefined) {
    query.latitude = params.latitude;
    query.longitude = params.longitude;
  }
  if (params?.history_limit !== undefined) {
    query.history_limit = params.history_limit;
  }

  const { data } = await apiClient.get<DashboardSummaryResponse>(
    "/api/v1/dashboard/summary",
    {
      params: query,
      signal: params?.signal,
    }
  );
  return data;
}
