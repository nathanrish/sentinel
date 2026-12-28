import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type VulnerabilityPage = components["schemas"]["VulnerabilityPage"];
export type VulnerabilityDetail = components["schemas"]["VulnerabilityDetail"];
export type Severity = components["schemas"]["Severity"];
export type EpssHistoryPoint = components["schemas"]["EpssHistoryPoint"];
export type MainScore = components["schemas"]["MainScore"];
export type CveDetail = components["schemas"]["CveDetail"];
export type AffectedProduct = components["schemas"]["AffectedProduct"];
export type NvdDetail = components["schemas"]["NvdDetail"];
export type EvidenceEntry = components["schemas"]["EvidenceEntry"];
export type SourceStatus = components["schemas"]["SourceStatus"];
export type ForecastOverview = components["schemas"]["ForecastOverview"];
export type Calibration = components["schemas"]["Calibration"];
export type Forecast = components["schemas"]["Forecast"];
export type AttackKind = components["schemas"]["AttackKind"];
export type AttackRelease = components["schemas"]["AttackRelease"];
export type AttackPage = components["schemas"]["AttackPage"];
export type AttackLink = components["schemas"]["AttackLink"];
export type AttackDetail = components["schemas"]["AttackDetail"];
export type AttackRelation = components["schemas"]["AttackRelation"];
export type AttackEvidence = components["schemas"]["AttackEvidence"];
export type TechniqueClaim = components["schemas"]["TechniqueClaim"];
export type TechniqueClaimPage = components["schemas"]["TechniqueClaimPage"];
export type GroupNames = components["schemas"]["GroupNames"];
export type ClaimedName = components["schemas"]["ClaimedName"];
export type ActorRecord = components["schemas"]["ActorRecord"];
export type NodeType = components["schemas"]["NodeType"];
export type GraphNode = components["schemas"]["GraphNode"];
export type GraphLink = components["schemas"]["GraphLink"];
export type GraphStatement = components["schemas"]["GraphStatement"];
export type GraphReview = components["schemas"]["GraphReview"];
export type NewReview = components["schemas"]["NewReview"];
export type GraphNeighbours = components["schemas"]["GraphNeighbours"];
export type AttackMatrix = components["schemas"]["AttackMatrix"];
export type Overview = components["schemas"]["Overview"];
export type ExploitedCve = components["schemas"]["ExploitedCve"];
export type LandscapeWeek = components["schemas"]["LandscapeWeek"];
export type EpssSummary = components["schemas"]["EpssSummary"];
export type Certificate = components["schemas"]["Certificate"];
export type CurrentSession = components["schemas"]["CurrentSession"];
export type Scenario = components["schemas"]["Scenario"];
export type ScenarioExample = components["schemas"]["ScenarioExample"];
export type ScenarioResult = components["schemas"]["ScenarioResult"];
export type ScenarioLimit = components["schemas"]["ScenarioLimit"];
export type DefencePlan = components["schemas"]["DefencePlan"];
export type AssumptionShift = components["schemas"]["AssumptionShift"];
export type StatedAssumption = components["schemas"]["Assumption"];
export type ExerciseSummary = components["schemas"]["ExerciseSummary"];
export type ExerciseRun = components["schemas"]["ExerciseRun"];
export type ExerciseEvent = components["schemas"]["ExerciseEvent"];
export type Run = components["schemas"]["Run"];
export type StandardsCatalogue = components["schemas"]["StandardsCatalogue"];
export type QuantumStandard = components["schemas"]["QuantumStandard"];
export type QuantumDeadline = components["schemas"]["QuantumDeadline"];
export type AlgorithmExposure = components["schemas"]["AlgorithmExposure"];
export type Exposure = components["schemas"]["Exposure"];
export type Purpose = components["schemas"]["Purpose"];
export type Session = components["schemas"]["CurrentSession"];
export type Experiment = components["schemas"]["ExperimentSummary"];
export type ExperimentDetail = components["schemas"]["ExperimentDetail"];
export type ExperimentRun = components["schemas"]["ExperimentRun"];
export type Replay = components["schemas"]["Replay"];
export type ForecastEvidence = components["schemas"]["ForecastEvidence"];
export type ReadingList = components["schemas"]["ReadingList"];
export type ReadingListDay = components["schemas"]["ReadingListDay"];
export type ReadingListItem = components["schemas"]["ReadingListItem"];
export type ReadingListRecord = components["schemas"]["ReadingListRecord"];
export type ModelRegistry = components["schemas"]["ModelRegistry"];
export type PromotionRequest = components["schemas"]["PromotionRequest"];
export type CryptoInventory = components["schemas"]["CryptoInventory"];
export type InventorySummary = components["schemas"]["InventorySummary"];
export type NewInventory = components["schemas"]["NewInventory"];
export type CryptoSystem = components["schemas"]["System"];
export type PlanningAssumptions = components["schemas"]["PlanningAssumptions"];
export type YearRange = components["schemas"]["YearRange"];
export type YearMargin = components["schemas"]["YearMargin"];
export type MigrationStep = components["schemas"]["MigrationStep"];
export type QuantumMigrationPlan = components["schemas"]["QuantumMigrationPlan"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

const client = createClient<paths>({
  baseUrl: window.location.origin,
  fetch: (request) => globalThis.fetch(request),
});

/** Return the data of a call, or throw an ApiError with the reason the server gave. */
async function unwrap<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>) {
  const { data, error, response } = await call;
  if (data !== undefined) {
    return data;
  }
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  throw new ApiError(
    response.status,
    typeof detail === "string" ? detail : `The server answered with status ${response.status}.`,
  );
}

export interface VulnerabilityQuery {
  scope?: "exploited" | "all";
  severity?: Severity;
  cwe?: string;
  published_from?: string;
  published_to?: string;
  search?: string;
  ransomware_only?: boolean;
  added_from?: string;
  added_to?: string;
  include_removed?: boolean;
  limit: number;
  offset: number;
}

export interface AttackQuery {
  version?: string;
  kind: AttackKind;
  search?: string;
  include_retired?: boolean;
  limit: number;
  offset: number;
}

export interface AttackObjectKey {
  kind: AttackKind;
  attack_id: string;
}

export interface RelationQuery {
  version?: string;
  related: AttackKind;
  limit: number;
  offset: number;
}

export interface CertificateQuery {
  search?: string;
  software?: string;
  limit: number;
  offset: number;
}

/** Where a link leads to sign in. The server sends the browser on to Google. */
export const SIGN_IN_ADDRESS = "/api/v1/sign-in";

export const api = {
  session: (signal: AbortSignal) => unwrap(client.GET("/api/v1/session", { signal })),
  signOut: async () => {
    const { response } = await client.DELETE("/api/v1/session");
    // The session may have ended before.
    if (!response.ok && response.status !== 401) {
      throw new ApiError(response.status, "You are still signed in. Try again.");
    }
  },
  overview: (signal: AbortSignal) => unwrap(client.GET("/api/v1/overview", { signal })),
  attackMatrix: (version: string | undefined, signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/attack/matrix", { params: { query: { version } }, signal })),
  vulnerabilities: (query: VulnerabilityQuery, signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/vulnerabilities", { params: { query }, signal })),
  vulnerability: (cveId: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/vulnerabilities/{cve_id}", {
        params: { path: { cve_id: cveId } },
        signal,
      }),
    ),
  epssHistory: (cveId: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/vulnerabilities/{cve_id}/epss", {
        params: { path: { cve_id: cveId } },
        signal,
      }),
    ),
  evidence: (cveId: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/vulnerabilities/{cve_id}/evidence", {
        params: { path: { cve_id: cveId } },
        signal,
      }),
    ),
  techniqueClaims: (cveId: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/vulnerabilities/{cve_id}/techniques", {
        params: { path: { cve_id: cveId } },
        signal,
      }),
    ),
  techniqueVulnerabilities: (
    attackId: string,
    query: { version?: string; limit: number; offset: number },
    signal: AbortSignal,
  ) =>
    unwrap(
      client.GET("/api/v1/attack/objects/technique/{attack_id}/vulnerabilities", {
        params: { path: { attack_id: attackId }, query },
        signal,
      }),
    ),
  graph: (
    { type, key }: Pick<GraphNode, "type" | "key">,
    query: { limit: number; on?: string },
    signal: AbortSignal,
  ) =>
    unwrap(
      client.GET("/api/v1/graph/{node_type}/{key}", {
        params: { path: { node_type: type, key }, query },
        signal,
      }),
    ),
  reviewLink: (review: NewReview) => unwrap(client.POST("/api/v1/graph/reviews", { body: review })),
  vendors: (search: string, limit: number, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/vendors", { params: { query: { search, limit, offset: 0 } }, signal }),
    ),
  attackReleases: (signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/attack/releases", { signal })),
  attackObjects: (query: AttackQuery, signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/attack/objects", { params: { query }, signal })),
  attackObject: (path: AttackObjectKey, version: string | undefined, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/attack/objects/{kind}/{attack_id}", {
        params: { path, query: { version } },
        signal,
      }),
    ),
  groupNames: (attackId: string, version: string | undefined, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/attack/objects/group/{attack_id}/names", {
        params: { path: { attack_id: attackId }, query: { version } },
        signal,
      }),
    ),
  attackRelations: (path: AttackObjectKey, query: RelationQuery, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/attack/objects/{kind}/{attack_id}/relationships", {
        params: { path, query },
        signal,
      }),
    ),
  certificates: (query: CertificateQuery, signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/certificates", { params: { query }, signal })),
  forecast: (signal: AbortSignal) => unwrap(client.GET("/api/v1/forecasts/kev-weekly", { signal })),
  scenarioExample: (signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/scenarios/example", { signal })),
  exercises: (signal: AbortSignal) => unwrap(client.GET("/api/v1/exercises", { signal })),
  exercise: (id: string, seed: number, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/exercises/{exercise_id}", {
        params: { path: { exercise_id: id }, query: { seed } },
        signal,
      }),
    ),
  quantumStandards: (signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/quantum/standards", { signal })),
  quantumExposure: (names: string[], signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/quantum/exposure", { params: { query: { name: names } }, signal })),
  replay: (at: string, signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/replay", { params: { query: { at } }, signal })),
  forecastEvidence: (id: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/forecasts/{forecast_id}/evidence", {
        params: { path: { forecast_id: id } },
        signal,
      }),
    ),
  readingList: (signal: AbortSignal) => unwrap(client.GET("/api/v1/reading-list", { signal })),
  experiments: (signal: AbortSignal) => unwrap(client.GET("/api/v1/lab/experiments", { signal })),
  experiment: (id: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/lab/experiments/{experiment_id}", {
        params: { path: { experiment_id: id } },
        signal,
      }),
    ),
  models: (signal: AbortSignal) => unwrap(client.GET("/api/v1/models/kev-30-days", { signal })),
  promoteModel: (promotion: PromotionRequest) =>
    unwrap(client.POST("/api/v1/models/kev-30-days/promotions", { body: promotion })),
  inventories: (signal: AbortSignal) =>
    unwrap(client.GET("/api/v1/quantum/inventories", { signal })),
  inventory: (id: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/quantum/inventories/{inventory_id}", {
        params: { path: { inventory_id: id } },
        signal,
      }),
    ),
  importInventory: (inventory: NewInventory) =>
    unwrap(client.POST("/api/v1/quantum/inventories", { body: inventory })),
  planMigration: (id: string, assumptions: PlanningAssumptions) =>
    unwrap(
      client.POST("/api/v1/quantum/inventories/{inventory_id}/plan", {
        params: { path: { inventory_id: id } },
        body: assumptions,
      }),
    ),
  sources: (signal: AbortSignal) => unwrap(client.GET("/api/v1/sources", { signal })),
  runs: (sourceId: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/sources/{source_id}/runs", {
        params: { path: { source_id: sourceId } },
        signal,
      }),
    ),
};
