import { Route, Routes } from "react-router";
import { Layout } from "./components/Layout";
import { PageErrors } from "./components/PageErrors";
import { lazyPage } from "./lazyPage";

// The build puts each of these in a file of its own.
const AttackObjectPage = lazyPage("AttackObjectPage", () => import("./pages/AttackObjectPage"));
const AttackPage = lazyPage("AttackPage", () => import("./pages/AttackPage"));
const BlogPage = lazyPage("BlogPage", () => import("./pages/BlogPage"));
const BlogPostPage = lazyPage("BlogPostPage", () => import("./pages/BlogPostPage"));
const CertificatesPage = lazyPage("CertificatesPage", () => import("./pages/CertificatesPage"));
const EvidencePage = lazyPage("EvidencePage", () => import("./pages/EvidencePage"));
const ExercisesPage = lazyPage("ExercisesPage", () => import("./pages/ExercisesPage"));
const ExperimentPage = lazyPage("ExperimentPage", () => import("./pages/ExperimentPage"));
const ForecastPage = lazyPage("ForecastPage", () => import("./pages/ForecastPage"));
const GraphPage = lazyPage("GraphPage", () => import("./pages/GraphPage"));
const GraphStartPage = lazyPage("GraphStartPage", () => import("./pages/GraphStartPage"));
const InventoriesPage = lazyPage("InventoriesPage", () => import("./pages/InventoriesPage"));
const InventoryPage = lazyPage("InventoryPage", () => import("./pages/InventoryPage"));
const LabPage = lazyPage("LabPage", () => import("./pages/LabPage"));
const ModelsPage = lazyPage("ModelsPage", () => import("./pages/ModelsPage"));
const NotFoundPage = lazyPage("NotFoundPage", () => import("./pages/NotFoundPage"));
const OverviewPage = lazyPage("OverviewPage", () => import("./pages/OverviewPage"));
const QuantumPage = lazyPage("QuantumPage", () => import("./pages/QuantumPage"));
const ReadingListPage = lazyPage("ReadingListPage", () => import("./pages/ReadingListPage"));
const ReplayPage = lazyPage("ReplayPage", () => import("./pages/ReplayPage"));
const ScenariosPage = lazyPage("ScenariosPage", () => import("./pages/ScenariosPage"));
const SourcesPage = lazyPage("SourcesPage", () => import("./pages/SourcesPage"));
const VulnerabilitiesPage = lazyPage(
  "VulnerabilitiesPage",
  () => import("./pages/VulnerabilitiesPage"),
);
const VulnerabilityPage = lazyPage("VulnerabilityPage", () => import("./pages/VulnerabilityPage"));
const WelcomePage = lazyPage("WelcomePage", () => import("./pages/WelcomePage"));

export function App() {
  return (
    <Routes>
      <Route
        index
        element={
          <PageErrors>
            <WelcomePage />
          </PageErrors>
        }
      />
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
