import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useBackendHealth } from "./components/BackendStatusBadge";
import { Layout } from "./components/Layout";
import { SessionRegistryProvider } from "./context/SessionRegistryContext";
import { AiDemoAppraisalPage } from "./pages/AiDemoAppraisalPage";
import { AppraisalHistoryPage } from "./pages/AppraisalHistoryPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LandingPage } from "./pages/LandingPage";
import { MethodologyPage } from "./pages/MethodologyPage";
import { ModelLaboratoryPage } from "./pages/ModelLaboratoryPage";
import { NewAppraisalPage } from "./pages/NewAppraisalPage";
import { SessionAppraisalPage } from "./pages/SessionAppraisalPage";

export function App(): JSX.Element {
  const healthState = useBackendHealth();

  return (
    <SessionRegistryProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage healthState={healthState} />} />
          <Route element={<Layout healthState={healthState} />}>
            <Route path="/dashboard" element={<DashboardPage healthState={healthState} />} />
            <Route
              path="/appraisals/ai-demo"
              element={<AiDemoAppraisalPage healthState={healthState} />}
            />
            <Route
              path="/appraisals/new"
              element={<NewAppraisalPage healthState={healthState} />}
            />
            <Route
              path="/appraisals/sessions/:sessionId"
              element={<SessionAppraisalPage />}
            />
            <Route path="/appraisals/history" element={<AppraisalHistoryPage />} />
            <Route path="/model-lab" element={<ModelLaboratoryPage />} />
            <Route path="/methodology" element={<MethodologyPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </SessionRegistryProvider>
  );
}

export default App;
