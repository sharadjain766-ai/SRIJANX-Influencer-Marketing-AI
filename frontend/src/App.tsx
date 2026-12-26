import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ThemeProvider } from "@/lib/theme";
import { ToastProvider } from "@/lib/toast";
import { ApiStatusProvider } from "@/lib/status";
import { AppShell } from "@/components/AppShell";
import { LoadingState } from "@/components/ui";

const LandingPage = lazy(() =>
  import("@/pages/LandingPage").then((m) => ({ default: m.LandingPage }))
);
const DashboardPage = lazy(() =>
  import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const CampaignWizardPage = lazy(() =>
  import("@/pages/CampaignWizardPage").then((m) => ({ default: m.CampaignWizardPage }))
);
const PlanWorkspacePage = lazy(() =>
  import("@/pages/PlanWorkspacePage").then((m) => ({ default: m.PlanWorkspacePage }))
);
const CreatorsExplorerPage = lazy(() =>
  import("@/pages/CreatorsExplorerPage").then((m) => ({ default: m.CreatorsExplorerPage }))
);
const EvaluationLabPage = lazy(() =>
  import("@/pages/EvaluationLabPage").then((m) => ({ default: m.EvaluationLabPage }))
);
const CampaignHistoryPage = lazy(() =>
  import("@/pages/CampaignHistoryPage").then((m) => ({ default: m.CampaignHistoryPage }))
);

function RouteFallback() {
  return (
    <div className="p-2">
      <LoadingState label="Opening workspace view..." />
    </div>
  );
}

function LandingFallback() {
  return (
    <div className="min-h-screen bg-canvas flex items-center justify-center p-6">
      <div className="flex flex-col items-center gap-3 text-sm text-ink-muted">
        <div className="h-10 w-10 rounded-xl brand-gradient animate-pulse" />
        <span>Loading Spend It Right...</span>
      </div>
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <ApiStatusProvider>
          <BrowserRouter>
            <Routes>
              <Route
                path="/"
                element={
                  <Suspense fallback={<LandingFallback />}>
                    <LandingPage />
                  </Suspense>
                }
              />
              <Route
                path="/app"
                element={
                  <AppShell>
                    <Suspense fallback={<RouteFallback />}>
                      <DashboardPage />
                    </Suspense>
                  </AppShell>
                }
              />
              <Route
                path="/app/campaigns/new"
                element={
                  <AppShell>
                    <Suspense fallback={<RouteFallback />}>
                      <CampaignWizardPage />
                    </Suspense>
                  </AppShell>
                }
              />
              <Route
                path="/app/plans/:planId"
                element={
                  <AppShell>
                    <Suspense fallback={<RouteFallback />}>
                      <PlanWorkspacePage />
                    </Suspense>
                  </AppShell>
                }
              />
              <Route
                path="/app/creators"
                element={
                  <AppShell>
                    <Suspense fallback={<RouteFallback />}>
                      <CreatorsExplorerPage />
                    </Suspense>
                  </AppShell>
                }
              />
              <Route
                path="/app/eval"
                element={
                  <AppShell>
                    <Suspense fallback={<RouteFallback />}>
                      <EvaluationLabPage />
                    </Suspense>
                  </AppShell>
                }
              />
              <Route
                path="/app/history"
                element={
                  <AppShell>
                    <Suspense fallback={<RouteFallback />}>
                      <CampaignHistoryPage />
                    </Suspense>
                  </AppShell>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </ApiStatusProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
