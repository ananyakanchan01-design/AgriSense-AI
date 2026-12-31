import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BarChart3,
  BookOpenCheck,
  CloudSun,
  History,
  LayoutDashboard,
  Leaf,
  Menu,
  Settings,
  Sprout,
  X,
} from "lucide-react";
import { API_BASE_URL } from "../../api/client";
import { cn } from "../../utils/format";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/disease-detection", label: "Disease Detection", icon: Leaf, end: false },
  { to: "/crop-recommendation", label: "Crop Recommendation", icon: Sprout, end: false },
  { to: "/weather", label: "Weather Intelligence", icon: CloudSun, end: false },
  { to: "/assistant", label: "AI Assistant", icon: BookOpenCheck, end: false },
  { to: "/prediction-history", label: "Prediction History", icon: History, end: false },
  { to: "/model-performance", label: "Model Performance", icon: BarChart3, end: false },
  { to: "/settings", label: "Profile & Settings", icon: Settings, end: false },
];

const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
  "/": {
    title: "Overview Dashboard",
    subtitle: "Live backend status, model readiness, and recent crop intelligence activity",
  },
  "/disease-detection": {
    title: "Crop Disease Detection",
    subtitle: "Upload leaf imagery for classification and Grad-CAM explainability",
  },
  "/crop-recommendation": {
    title: "Crop Recommendation",
    subtitle: "Soil nutrient and climate suitability powered by the trained Random Forest model",
  },
  "/weather": {
    title: "Weather Intelligence",
    subtitle: "Live Open-Meteo weather, 7-day forecast, and rule-based agricultural risk alerts",
  },
  "/assistant": {
    title: "AI Farming Assistant",
    subtitle: "Citation-backed agricultural Q&A grounded in verified extension documents (RAG)",
  },
  "/prediction-history": {
    title: "Prediction History",
    subtitle: "Persisted database log of real predictions returned by the FastAPI backend",
  },
  "/model-performance": {
    title: "Model Performance",
    subtitle: "Measured cross-validation, validation, and held-out test evaluation metrics",
  },
  "/settings": {
    title: "Platform Settings",
    subtitle: "API connection details, environment summary, and upcoming roadmap",
  },
};

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const pageMeta = PAGE_TITLES[location.pathname] ?? {
    title: "AgriSense AI",
    subtitle: "Smart Agriculture & Crop Intelligence",
  };

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav className="mt-6 flex-1 space-y-1 px-3">
      {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition",
              isActive
                ? "bg-forest-800 text-white shadow-sm"
                : "text-emerald-100/80 hover:bg-forest-900 hover:text-white"
            )
          }
        >
          <Icon className="h-4 w-4 shrink-0" />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-canvas text-stone-900 lg:flex">
      {/* Desktop sidebar */}
      <aside className="hidden lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:bg-forest-950 lg:text-white">
        <div className="flex items-center gap-3 border-b border-forest-900 px-5 py-5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest-700">
            <Sprout className="h-5 w-5 text-emerald-100" />
          </div>
          <div>
            <p className="text-base font-semibold tracking-tight">AgriSense AI</p>
            <p className="text-[11px] text-emerald-200/75">Crop Intelligence</p>
          </div>
        </div>

        {renderNavLinks()}

        <div className="border-t border-forest-900 p-4">
          <div className="rounded-xl bg-forest-900/70 p-3 text-xs text-emerald-100/80">
            <p className="font-medium text-emerald-100">Experimental Prototype</p>
            <p className="mt-1 leading-relaxed text-emerald-200/70">
              All results require verification with certified agricultural guidance.
            </p>
          </div>
        </div>
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <button
            type="button"
            aria-label="Close navigation menu"
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[82vw] flex-col bg-forest-950 text-white shadow-xl">
            <div className="flex items-center justify-between border-b border-forest-900 px-5 py-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-forest-700">
                  <Sprout className="h-5 w-5 text-emerald-100" />
                </div>
                <span className="font-semibold">AgriSense AI</span>
              </div>
              <button
                type="button"
                aria-label="Close menu"
                onClick={() => setMobileOpen(false)}
                className="rounded-lg p-1.5 text-emerald-100 hover:bg-forest-900"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {renderNavLinks(() => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-[#e3eae5] bg-white/95 backdrop-blur">
          <div className="flex items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                aria-label="Open navigation menu"
                onClick={() => setMobileOpen(true)}
                className="rounded-xl border border-stone-200 p-2 text-stone-700 hover:bg-sage-50 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="min-w-0">
                <h1 className="truncate text-lg font-semibold tracking-tight text-stone-900 sm:text-xl">
                  {pageMeta.title}
                </h1>
                <p className="hidden truncate text-xs text-stone-500 sm:block">
                  {pageMeta.subtitle}
                </p>
              </div>
            </div>

            <div className="hidden shrink-0 items-center gap-2 rounded-full bg-sage-50 px-3 py-1.5 text-xs font-medium text-forest-800 ring-1 ring-inset ring-[#d5e5dc] sm:inline-flex">
              <span className="h-1.5 w-1.5 rounded-full bg-forest-600" />
              API: {API_BASE_URL}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>

        <footer className="border-t border-[#e3eae5] bg-white px-4 py-4 text-xs text-stone-500 sm:px-6 lg:px-8">
          AgriSense AI — Experimental decision-support platform. Predictions are generated by
          real backend models where available and never fabricated. Verify decisions with local
          agronomic experts.
        </footer>
      </div>
    </div>
  );
}
