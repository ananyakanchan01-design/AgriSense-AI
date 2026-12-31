import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { LoadingState } from "./components/common/StateBanner";
import { AppLayout } from "./components/layout/AppLayout";
import { LocationProvider } from "./context/LocationContext";

// Route-level code splitting to reduce initial JS payload
const Dashboard = lazy(() => import("./pages/Dashboard"));
const DiseaseDetection = lazy(() => import("./pages/DiseaseDetection"));
const CropRecommendation = lazy(() => import("./pages/CropRecommendation"));
const WeatherPage = lazy(() => import("./pages/WeatherPage"));
const AssistantPage = lazy(() => import("./pages/AssistantPage"));
const PredictionHistory = lazy(() => import("./pages/PredictionHistory"));
const ModelPerformance = lazy(() => import("./pages/ModelPerformance"));
const Settings = lazy(() => import("./pages/Settings"));

function PageLoader() {
  return <LoadingState label="Loading page…" />;
}

export default function App() {
  return (
    <LocationProvider>
      <Routes>
        <Route element={<AppLayout />}>
          <Route
            path="/"
            element={
              <Suspense fallback={<PageLoader />}>
                <Dashboard />
              </Suspense>
            }
          />
          <Route
            path="/disease-detection"
            element={
              <Suspense fallback={<PageLoader />}>
                <DiseaseDetection />
              </Suspense>
            }
          />
          <Route
            path="/crop-recommendation"
            element={
              <Suspense fallback={<PageLoader />}>
                <CropRecommendation />
              </Suspense>
            }
          />
          <Route
            path="/weather"
            element={
              <Suspense fallback={<PageLoader />}>
                <WeatherPage />
              </Suspense>
            }
          />
          <Route
            path="/assistant"
            element={
              <Suspense fallback={<PageLoader />}>
                <AssistantPage />
              </Suspense>
            }
          />
          <Route
            path="/prediction-history"
            element={
              <Suspense fallback={<PageLoader />}>
                <PredictionHistory />
              </Suspense>
            }
          />
          <Route
            path="/model-performance"
            element={
              <Suspense fallback={<PageLoader />}>
                <ModelPerformance />
              </Suspense>
            }
          />
          <Route
            path="/settings"
            element={
              <Suspense fallback={<PageLoader />}>
                <Settings />
              </Suspense>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </LocationProvider>
  );
}
