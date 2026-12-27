import { apiClient } from "./client";
import type { DiseaseExplainResponse, DiseasePredictResponse } from "../types/api";

export async function predictDisease(
  file: File,
  topK = 3
): Promise<DiseasePredictResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post<DiseasePredictResponse>(
    `/api/v1/disease/predict?top_k=${encodeURIComponent(String(topK))}`,
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return data;
}

export async function explainDisease(file: File): Promise<DiseaseExplainResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post<DiseaseExplainResponse>(
    "/api/v1/disease/explain",
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return data;
}
