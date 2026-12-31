import { Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { LocationProvider } from "./context/LocationContext";
import AssistantPage from "./pages/AssistantPage";
import CropRecommendation from "./pages/CropRecommendation";
import Dashboard from "./pages/Dashboard";
import DiseaseDetection from "./pages/DiseaseDetection";
import ModelPerformance from "./pages/ModelPerformance";
import PredictionHistory from "./pages/PredictionHistory";
import Settings from "./pages/Settings";
import WeatherPage from "./pages/WeatherPage";

export default function App() {
  return (
    <LocationProvider>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/disease-detection" element={<DiseaseDetection />} />
          <Route path="/crop-recommendation" element={<CropRecommendation />} />
          <Route path="/weather" element={<WeatherPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/prediction-history" element={<PredictionHistory />} />
          <Route path="/model-performance" element={<ModelPerformance />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </LocationProvider>
  );
}
