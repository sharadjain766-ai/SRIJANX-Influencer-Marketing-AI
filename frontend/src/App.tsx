import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ThemeProvider } from "@/lib/theme";
import { AppShell } from "@/components/AppShell";
import { LandingPage } from "@/pages/LandingPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { CampaignWizardPage } from "@/pages/CampaignWizardPage";
import { PlanWorkspacePage } from "@/pages/PlanWorkspacePage";
import { CreatorsExplorerPage } from "@/pages/CreatorsExplorerPage";
import { EvaluationLabPage } from "@/pages/EvaluationLabPage";
import { CampaignHistoryPage } from "@/pages/CampaignHistoryPage";

export function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route
            path="/app"
            element={
              <AppShell>
                <DashboardPage />
              </AppShell>
            }
          />
          <Route
            path="/app/campaigns/new"
            element={
              <AppShell>
                <CampaignWizardPage />
              </AppShell>
            }
          />
          <Route
            path="/app/plans/:planId"
            element={
              <AppShell>
                <PlanWorkspacePage />
              </AppShell>
            }
          />
          <Route
            path="/app/creators"
            element={
              <AppShell>
                <CreatorsExplorerPage />
              </AppShell>
            }
          />
          <Route
            path="/app/eval"
            element={
              <AppShell>
                <EvaluationLabPage />
              </AppShell>
            }
          />
          <Route
            path="/app/history"
            element={
              <AppShell>
                <CampaignHistoryPage />
              </AppShell>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
