import { Navigate, Route, Routes } from "react-router";
import { Layout } from "./components/Layout";
import { AttackObjectPage } from "./pages/AttackObjectPage";
import { AttackPage } from "./pages/AttackPage";
import { ForecastPage } from "./pages/ForecastPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { SourcesPage } from "./pages/SourcesPage";
import { VulnerabilitiesPage } from "./pages/VulnerabilitiesPage";
import { VulnerabilityPage } from "./pages/VulnerabilityPage";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/vulnerabilities" replace />} />
        <Route path="vulnerabilities" element={<VulnerabilitiesPage />} />
        <Route path="vulnerabilities/:cveId" element={<VulnerabilityPage />} />
        <Route path="attack" element={<AttackPage />} />
        <Route path="attack/:kind/:attackId" element={<AttackObjectPage />} />
        <Route path="forecast" element={<ForecastPage />} />
        <Route path="sources" element={<SourcesPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
