import type { ModelStatusEntry, PredictionHistoryItem } from "./api";
import type {
  AgriculturalRiskAlert,
  CurrentWeatherData,
  DailyForecastItem,
  RiskSeverity,
} from "./weather";

export interface DashboardCountEntry {
  label: string;
  count: number;
}

export interface DashboardActivityPoint {
  date: string;
  crop_count: number;
  disease_count: number;
  total: number;
}

export interface DashboardWeatherSection {
  available: boolean;
  status: "ok" | "location_not_selected" | "unavailable";
  error: string | null;
  source: string | null;
  attribution: string | null;
  latitude: number | null;
  longitude: number | null;
  timezone: string | null;
  retrieved_at: string | null;
  overall_severity: RiskSeverity | null;
  rule_version: string | null;
  current: CurrentWeatherData | null;
  daily: DailyForecastItem[];
  alerts: AgriculturalRiskAlert[];
}

export interface DashboardAssistantSection {
  available: boolean;
  generation_mode: string;
  llm_available: boolean;
  documents_indexed: number;
  chunks_indexed: number;
  error: string | null;
}

export interface DashboardMetricsSnapshot {
  crop_test_macro_f1: number | null;
  crop_model_name: string | null;
  disease_test_accuracy: number | null;
  disease_test_macro_f1: number | null;
  disease_model_name: string | null;
}

export interface DashboardSummaryResponse {
  success: boolean;
  generated_at: string;
  auth_scoping: string;
  auth_notice: string;
  models: {
    crop_recommendation?: ModelStatusEntry;
    disease_detection?: ModelStatusEntry;
  };
  models_loaded: {
    disease_detection: boolean;
    crop_recommendation: boolean;
    weather_risk_rules: boolean;
    rag_assistant: boolean;
  };
  metrics_snapshot: DashboardMetricsSnapshot;
  total_predictions_in_window: number;
  latest_crop_prediction: PredictionHistoryItem | null;
  latest_disease_prediction: PredictionHistoryItem | null;
  crop_distribution: DashboardCountEntry[];
  disease_distribution: DashboardCountEntry[];
  activity_by_date: DashboardActivityPoint[];
  recent_activity: PredictionHistoryItem[];
  weather: DashboardWeatherSection;
  assistant: DashboardAssistantSection;
}
