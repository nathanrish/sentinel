import { Route, Routes } from "react-router";
import { Layout } from "./components/Layout";
import { AttackObjectPage } from "./pages/AttackObjectPage";
import { AttackPage } from "./pages/AttackPage";
import { BlogPage } from "./pages/BlogPage";
import { BlogPostPage } from "./pages/BlogPostPage";
import { CertificatesPage } from "./pages/CertificatesPage";
import { EvidencePage } from "./pages/EvidencePage";
import { ExercisesPage } from "./pages/ExercisesPage";
import { ExperimentPage } from "./pages/ExperimentPage";
import { ForecastPage } from "./pages/ForecastPage";
import { GraphPage } from "./pages/GraphPage";
import { GraphStartPage } from "./pages/GraphStartPage";
import { InventoriesPage } from "./pages/InventoriesPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LabPage } from "./pages/LabPage";
import { ModelsPage } from "./pages/ModelsPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { OverviewPage } from "./pages/OverviewPage";
import { QuantumPage } from "./pages/QuantumPage";
import { ReadingListPage } from "./pages/ReadingListPage";
import { ReplayPage } from "./pages/ReplayPage";
import { ScenariosPage } from "./pages/ScenariosPage";
import { SourcesPage } from "./pages/SourcesPage";
import { VulnerabilitiesPage } from "./pages/VulnerabilitiesPage";
import { VulnerabilityPage } from "./pages/VulnerabilityPage";
import { WelcomePage } from "./pages/WelcomePage";

export function App() {
  return (
    <Routes>
      <Route index element={<WelcomePage />} />
      <Route element={<Layout />}>
        <Route path="command-center" element={<OverviewPage />} />
        <Route path="vulnerabilities" element={<VulnerabilitiesPage />} />
        <Route path="vulnerabilities/:cveId" element={<VulnerabilityPage />} />
        <Route path="attack" element={<AttackPage />} />
        <Route path="attack/:kind/:attackId" element={<AttackObjectPage />} />
        <Route path="graph" element={<GraphStartPage />} />
        <Route path="graph/:type/:key" element={<GraphPage />} />
        <Route path="certificates" element={<CertificatesPage />} />
        <Route path="forecast" element={<ForecastPage />} />
        <Route path="forecast/:forecastId/evidence" element={<EvidencePage />} />
        <Route path="reading-list" element={<ReadingListPage />} />
        <Route path="replay" element={<ReplayPage />} />
        <Route path="lab" element={<LabPage />} />
        <Route path="lab/:experimentId" element={<ExperimentPage />} />
        <Route path="models" element={<ModelsPage />} />
        <Route path="scenarios" element={<ScenariosPage />} />
        <Route path="exercises/:exerciseId?" element={<ExercisesPage />} />
        <Route path="quantum" element={<QuantumPage />} />
        <Route path="quantum/inventories" element={<InventoriesPage />} />
        <Route path="quantum/inventories/:inventoryId" element={<InventoryPage />} />
        <Route path="blog" element={<BlogPage />} />
        <Route path="blog/:slug" element={<BlogPostPage />} />
        <Route path="sources" element={<SourcesPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
