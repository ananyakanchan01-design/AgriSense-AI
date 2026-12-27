// Backwards-compatible re-export shim for Day 1 imports
export { API_BASE_URL, apiClient } from "../api/client";
export { getHealth as fetchHealth } from "../api/health";
export type { HealthResponse } from "../types/api";
