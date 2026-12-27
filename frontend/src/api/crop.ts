import { apiClient } from "./client";
import type { CropRecommendRequest, CropRecommendResponse } from "../types/api";

export async function recommendCrop(
  payload: CropRecommendRequest
): Promise<CropRecommendResponse> {
  const { data } = await apiClient.post<CropRecommendResponse>(
    "/api/v1/crop/recommend",
    payload
  );
  return data;
}
