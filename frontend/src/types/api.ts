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

export interface ModelStatusEntry {
  available: boolean;
  model_name: string | null;
  model_version: string | null;
  artifact_path: string | null;
  error: string | null;
  num_classes?: number;
  feature_order?: string[];
  gradcam_target_layer?: string;
  device?: string;
}

export interface ModelsStatusResponse {
  success: boolean;
  models: {
    crop_recommendation: ModelStatusEntry;
    disease_detection: ModelStatusEntry;
  };
}

export interface CropRecommendRequest {
  N: number;
  P: number;
  K: number;
  temperature: number;
  humidity: number;
  ph: number;
  rainfall: number;
  top_k?: number;
}

export interface CropCandidate {
  crop: string;
  confidence: number;
}

export interface CropRecommendResponse {
  success: boolean;
  prediction: {
    recommended_crop: string;
    confidence: number;
    top_k: CropCandidate[];
    feature_order: string[];
    model_name: string;
    model_version: string;
    inference_time_ms: number;
  };
  prediction_id: number | null;
  disclaimer: string;
}

export interface DiseaseCandidate {
  class_name: string;
  class_id: number;
  confidence: number;
}

export interface DiseasePredictResponse {
  success: boolean;
  prediction: {
    class_name: string;
    confidence: number;
    top_k: DiseaseCandidate[];
    model_name: string;
    model_version: string;
    gradcam_target_layer: string | null;
    inference_time_ms: number | null;
  };
  prediction_id: number | null;
  disclaimer: string;
}

export interface DiseaseExplainResponse {
  success: boolean;
  class_name: string;
  confidence: number;
  model_name: string;
  model_version: string;
  target_layer: string;
  heatmap_image_base64: string;
  image_mime_type: string;
  limitations: string;
}

export interface PredictionHistoryItem {
  id: number;
  module: string;
  model_name: string;
  model_version: string;
  predicted_label: string;
  confidence: number | null;
  input_summary: Record<string, unknown>;
  created_at: string;
}

export interface PredictionHistoryResponse {
  success: boolean;
  count: number;
  items: PredictionHistoryItem[];
}

export interface ClassificationMetrics {
  accuracy: number;
  precision_macro: number;
  recall_macro: number;
  f1_macro: number;
  f1_weighted: number;
  per_class_report?: Record<
    string,
    { precision?: number; recall?: number; "f1-score"?: number; support?: number } | number
  >;
  confusion_matrix?: number[][];
}

export interface CandidateModelResult {
  model_name: string;
  best_params: Record<string, unknown>;
  fit_time_sec: number;
  validation_metrics: ClassificationMetrics;
  cv_5fold_train: {
    accuracy_mean: number;
    accuracy_std: number;
    f1_macro_mean: number;
    f1_macro_std: number;
    f1_weighted_mean: number;
    f1_weighted_std: number;
  };
  model_size_kb: number;
  inference_ms_per_sample: number;
}

export interface CropTrainingSummary {
  generated_at_utc: string;
  selected_model_name: string;
  selection_criterion: string;
  dataset_splits: {
    train_rows: number;
    val_rows: number;
    test_rows: number;
  };
  candidates: Record<string, CandidateModelResult>;
  selected_held_out_test: {
    accuracy: number;
    precision_macro: number;
    recall_macro: number;
    f1_macro: number;
    f1_weighted: number;
    inference_ms_per_sample: number;
  };
}

export interface SelectedCropTestMetadata {
  model_version: string;
  selected_model_name: string;
  class_names: string[];
  held_out_test_metrics: ClassificationMetrics;
  limitations?: string[];
}

export interface ModelsMetricsResponse {
  success: boolean;
  crop_recommendation: {
    available: boolean;
    summary: CropTrainingSummary | null;
    selected_held_out_test: SelectedCropTestMetadata | null;
  };
  disease_detection: {
    available: boolean;
    reports: Record<string, unknown>;
    note: string | null;
  };
}
