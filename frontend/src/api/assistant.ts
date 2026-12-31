import { apiClient } from "./client";
import type {
  AssistantChatRequest,
  AssistantChatResponse,
  AssistantHealthResponse,
  AssistantSourcesResponse,
} from "../types/assistant";

export async function getAssistantHealth(): Promise<AssistantHealthResponse> {
  const { data } = await apiClient.get<AssistantHealthResponse>("/api/v1/assistant/health");
  return data;
}

export async function getAssistantSources(): Promise<AssistantSourcesResponse> {
  const { data } = await apiClient.get<AssistantSourcesResponse>("/api/v1/assistant/sources");
  return data;
}

export async function askAssistant(
  payload: AssistantChatRequest
): Promise<AssistantChatResponse> {
  const { data } = await apiClient.post<AssistantChatResponse>(
    "/api/v1/assistant/chat",
    payload,
    { timeout: 30000 }
  );
  return data;
}
