import { apiClient } from "./client";
import type { PredictionHistoryResponse } from "../types/api";

export async function getPredictionHistory(params?: {
  module?: string;
  limit?: number;
}): Promise<PredictionHistoryResponse> {
  const query = new URLSearchParams();
  if (params?.module) query.set("module", params.module);
  if (params?.limit) query.set("limit", String(params.limit));
  const qs = query.toString();
  const { data } = await apiClient.get<PredictionHistoryResponse>(
    `/api/v1/predictions/history${qs ? `?${qs}` : ""}`
  );
  return data;
}
