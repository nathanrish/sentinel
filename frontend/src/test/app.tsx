import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { expect, vi } from "vitest";
import { App } from "../App";
import type {
  AlgorithmExposure,
  AttackDetail,
  AttackMatrix,
  AttackPage,
  AttackRelation,
  AttackRelease,
  CryptoInventory,
  EpssHistoryPoint,
  EvidenceEntry,
  ExerciseRun,
  ExerciseSummary,
  ExploitedCve,
  Forecast,
  ForecastOverview,
  GraphNeighbours,
  LandscapeWeek,
  Overview,
  QuantumMigrationPlan,
  ScenarioExample,
  SourceStatus,
  StandardsCatalogue,
  TechniqueClaim,
  VulnerabilityDetail,
  VulnerabilityPage,
} from "../api/client";
import cryptoJson from "./crypto-inventory.json";
import exerciseJson from "./exercise-run.json";
import standardsJson from "./quantum-standards.json";
import scenarioJson from "./scenario-example.json";

export const source: SourceStatus = {
  id: "cisa-kev",
  name: "CISA KEV",
  homepage_url: "https://www.cisa.gov/kev",
  licence: "CC0-1.0",
  freshness: "fresh",
  last_success_at: "2026-12-23T19:00:00Z",
  source_version: "2026.12.23",
  last_failure: null,
};

export const detail: VulnerabilityDetail = {
  cve_id: "CVE-2026-1001",
  name: "Acme Gateway flaw",
  kev: {
    vendor: "Acme",
    product: "Gateway",
    date_added: "2026-12-20",
    due_date: "2026-12-27",
    ransomware_use: "known",
    listed: true,
    description: "A flaw in the gateway.",
    required_action: "Apply the update.",
    cwes: ["CWE-89"],
    notes: "",
    first_observed_at: "2026-12-23T19:00:00Z",
    removed_at: null,
  },
  published_at: "2026-12-18T09:00:00Z",
  rejected: false,
  score: { provider: "acme", version: "4.0", score: 8.7, severity: "high" },
  epss: { score: 0.0475, percentile: 0.9236, day: "2026-12-24", model_version: "v2026.06.15" },
  nvd: null,
  record: {
    issuer: "acme",
    description: "The record's description.",
    updated_at: "2026-12-19T09:00:00Z",
    scores: [
      { provider: "acme", version: "4.0", score: 8.7, severity: "high", vector: "CVSS:4.0/AV:N" },
      {
        provider: "CISA-ADP",
        version: "3.1",
        score: 9.8,
        severity: "critical",
        vector: "CVSS:3.1/AV:N",
      },
    ],
    no_score_reason: null,
    weaknesses: [{ provider: "acme", cwe_id: "CWE-79" }],
    affected: [
      {
        provider: "acme",
        vendor: "Acme",
        product: "Gateway",
        package: null,
        platforms: [],
        default_status: "unaffected",
        versions: [
          {
            version: "1.0",
            status: "affected",
            less_than: "1.4",
            less_than_or_equal: null,
            type: "semver",
            changes: [],
          },
        ],
      },
      {
        provider: "CISA-ADP",
        vendor: "acme",
        product: "gateway_firmware",
        package: null,
        platforms: [],
        default_status: "unknown",
        versions: [],
      },
    ],
    references: ["https://acme.test/advisory", "javascript:alert(1)"],
    record_url: "https://www.cve.org/CVERecord?id=CVE-2026-1001",
    retrieved_at: "2026-12-23T19:10:00Z",
    content_sha256: "cd".repeat(32),
  },
};

export const page: VulnerabilityPage = {
  items: [
    {
      cve_id: detail.cve_id,
      name: detail.name,
      products: "Acme Gateway",
      published_at: detail.published_at,
      rejected: detail.rejected,
      score: detail.score,
      epss: detail.epss,
      kev: detail.kev,
    },
  ],
  total: 60,
  limit: 25,
  offset: 0,
};

export const epssHistory: EpssHistoryPoint[] = [
  { day: "2026-06-10", score: 0.02, model_version: "v2025.03.14" },
  { day: "2026-06-15", score: 0.04, model_version: "v2026.06.15" },
  { day: "2026-12-24", score: 0.0475, model_version: "v2026.06.15" },
];

export const evidence: EvidenceEntry = {
  event_type: "kev_listed",
  event_time: "2026-12-20T00:00:00Z",
  observed_at: "2026-12-23T19:00:00Z",
  classification: "observed",
  source_name: "CISA KEV",
  source_url: "https://www.cisa.gov/kev",
  retrieved_at: "2026-12-23T19:00:00Z",
  content_sha256: "ab".repeat(32),
};

export const forecast: Forecast = {
  id: "7c5e8f0a-3f0c-4b57-9a83-1f1f4f0b8a01",
  week_start: "2026-12-28",
  week_end: "2027-01-03",
  model_version: "kev-weekly-negbin13/1",
  issued_at: "2026-12-23T19:05:00Z",
  data_cutoff: "2026-12-23T19:00:00Z",
  expected: 11.23,
  interval_level: 0.8,
  lower: 4,
  upper: 19,
  distribution: [0.02, 0.03, 0.05, 0.06, 0.12, 0.16, 0.2, 0.16, 0.12, 0.05, 0.03],
  outcome: null,
  corrections: [],
};

export const forecastOverview: ForecastOverview = {
  next_week_start: "2026-12-28",
  next: forecast,
  withheld: null,
  track_record: {
    scored: 0,
    log_score: null,
    mean_absolute_error: null,
    coverage: null,
    small_sample: true,
  },
  calibration: {
    status: "too few weeks",
    weeks: 0,
    weeks_needed: 26,
    coverage: null,
    lowest_coverage: 0.7,
    bins: [0, 0.2, 0.4, 0.6, 0.8].map((lower) => ({ lower, upper: lower + 0.2, weeks: 0 })),
  },
  earlier: [],
};

/** What the server answers for its made-up example. */
export const scenarioExample = scenarioJson as unknown as ScenarioExample;

/** What the server answers for one exercise and seed 1. */
export const exerciseRun = exerciseJson as unknown as ExerciseRun;
export const EXERCISE_PATH = `/api/v1/exercises/${exerciseRun.exercise.id}`;

export const cryptoInventory = cryptoJson.inventory as unknown as CryptoInventory;
export const migrationPlan = cryptoJson.plan as QuantumMigrationPlan;
export const INVENTORY_PATH = `/api/v1/quantum/inventories/${cryptoInventory.id}`;
/** Systems that need each other, as a plan names them. */
export const systemCycle = cryptoJson.cycle;

export const quantumStandards = standardsJson as StandardsCatalogue;

/** Answers of the server for a few names. It does not know any other. */
const EXPOSURES: Record<string, Partial<AlgorithmExposure>> = {
  "RSA-2048": { exposure: "vulnerable", purposes: ["key_establishment", "signature"] },
  X25519MLKEM768: { exposure: "hybrid", purposes: ["key_establishment"] },
  "ML-KEM-768": { exposure: "resistant", purposes: ["key_establishment"] },
  "AES-256": { exposure: "symmetric" },
  MD5: { exposure: "weak_today" },
  "Falcon-512": { exposure: "unstandardised", purposes: ["signature"] },
};

const exposureOf = (name: string): AlgorithmExposure => ({
  name,
  exposure: "unknown",
  purposes: [],
  not_understood: name in EXPOSURES ? [] : [name],
  ...EXPOSURES[name],
});

const exercises: ExerciseSummary[] = [
  exerciseRun.exercise,
  {
    id: "disruption",
    title: "Systems held to ransom",
    situation: "An intruder prepares to make systems unusable.",
    goal: "Central systems stand still",
  },
];

export const attackRelease: AttackRelease = {
  version: "20.2",
  released_at: "2026-12-23T17:20:18Z",
  retrieved_at: "2026-12-24T09:00:00Z",
  source_url: "https://example.test/enterprise-attack-20.2.json",
  copyright: "Copyright 2015-2026, The MITRE Corporation.",
};

export const attackPage: AttackPage = {
  release: attackRelease,
  items: [
    {
      kind: "technique",
      attack_id: "T1059.001",
      name: "PowerShell",
      aliases: [],
      tactics: ["TA0002"],
      platforms: ["Windows"],
      revoked: false,
      deprecated: false,
    },
  ],
  total: 1,
  limit: 25,
  offset: 0,
};

export const technique: AttackDetail = {
  release: attackRelease,
  kind: "technique",
  attack_id: "T1059.001",
  name: "PowerShell",
  description:
    "Adversaries may abuse <code>powershell.exe</code>, as [APT28](https://attack.mitre.org/groups/G0007) did.(Citation: Report A)",
  aliases: [],
  platforms: ["Windows"],
  revoked: false,
  deprecated: false,
  url: "https://attack.mitre.org/techniques/T1059/001",
  updated_at: "2026-11-04T03:09:58Z",
  tactics: [{ kind: "tactic", attack_id: "TA0002", name: "Execution" }],
  parent: { kind: "technique", attack_id: "T1059", name: "Command and Scripting Interpreter" },
  techniques: [],
  replaced_by: null,
  related: [
    { kind: "group", count: 1 },
    { kind: "mitigation", count: 1 },
  ],
  references: [],
};

export const attackRelation: AttackRelation = {
  type: "uses",
  direction: "incoming",
  other: { kind: "group", attack_id: "G0007", name: "APT28" },
  description: "[APT28](https://attack.mitre.org/groups/G0007) downloads and executes scripts.",
  source_name: "MITRE ATT&CK for Enterprise",
  classification: "source_claim",
  evidence: [
    { name: "Report A", citation: "A. (2020). A report.", url: "https://example.test/report-a" },
  ],
};

export const claim: TechniqueClaim = {
  cve_id: detail.cve_id,
  cve_name: detail.name,
  type: "exploitation_technique",
  technique_id: "T1190",
  technique: { kind: "technique", attack_id: "T1190", name: "Exploit Public-Facing Application" },
  replaced_by: null,
  attack_version: "16.1",
  comment: "Attackers send a crafted request.",
  report_urls: ["https://reports.test/one"],
  source_name: "CTID mappings",
  source_url: "https://ctid.test",
  classification: "source_claim",
  observed_at: "2026-12-25T09:40:00Z",
};

export const neighbours: GraphNeighbours = {
  known_at: null,
  node: { type: "vulnerability", key: detail.cve_id, name: detail.name },
  sections: [
    {
      type: "technique",
      links: [
        {
          relation: "exploitation_technique",
          direction: "outgoing",
          node: { type: "technique", key: "T1190", name: "Exploit Public-Facing Application" },
          reviews: [],
          statements: [
            {
              source_name: "CTID mappings",
              classification: "source_claim",
              text: "Attackers send a crafted request.",
              known_since: "2026-12-25T09:40:00Z",
              evidence: [{ name: "reports.test", url: "https://reports.test/one" }],
            },
          ],
        },
      ],
      total: 1,
      cut: false,
    },
  ],
};

const exploited = (changes: Partial<ExploitedCve>): ExploitedCve => ({
  cve_id: detail.cve_id,
  name: detail.name,
  vendor: "Acme",
  product: "Gateway",
  date_added: "2026-12-20",
  ransomware_use: "known",
  cwes: ["CWE-89"],
  published_on: "2026-12-18",
  cvss_score: 8.7,
  cvss_severity: "high",
  cvss_version: "4.0",
  cvss_provider: "acme",
  epss_score: 0.0475,
  ...changes,
});

const week = (week_start: string, count: number): LandscapeWeek => ({
  week_start,
  scored: Array.from({ length: 20 }, (_, band) => (band === 17 ? count : 0)),
  unscored: 2,
});

export const overview: Overview = {
  built_at: "2026-12-24T18:00:00Z",
  severities: [
    { severity: "critical", count: 300 },
    { severity: "high", count: 1200 },
    { severity: null, count: 500 },
  ],
  landscape: [week("2026-12-07", 40), week("2026-12-14", 58), week("2026-12-21", 9)],
  exploited: [
    exploited({}),
    exploited({
      cve_id: "CVE-2026-1002",
      name: "Globex Mail flaw",
      vendor: "Globex",
      product: "Mail",
      date_added: "2026-11-30",
      ransomware_use: "unknown",
      cwes: ["CWE-79"],
      epss_score: null,
    }),
    exploited({
      cve_id: "CVE-2026-1003",
      name: "Acme Portal flaw",
      product: "Portal",
      date_added: "2026-03-02",
      ransomware_use: "unknown",
      cwes: ["CWE-89"],
      published_on: "2026-02-27",
    }),
  ],
  epss: {
    day: "2026-12-24",
    model_version: "v2026.06.15",
    rises_since: "2026-12-17",
    rises: [
      {
        cve_id: "CVE-2026-2001",
        name: "Initech flaw",
        before: 0.02,
        after: 0.31,
        exploited: false,
      },
    ],
  },
};

export const attackMatrix: AttackMatrix = {
  release: attackRelease,
  tactics: [
    { kind: "tactic", attack_id: "TA0002", name: "Execution" },
    { kind: "tactic", attack_id: "TA0001", name: "Initial Access" },
  ],
  techniques: [
    { attack_id: "T1059", name: "Scripting", tactics: ["TA0002"], groups: 126 },
    { attack_id: "T1566", name: "Phishing", tactics: ["TA0001"], groups: 100 },
    { attack_id: "T1204", name: "User Execution", tactics: ["TA0002"], groups: 0 },
  ],
};

const TECHNIQUE_PATH = "/api/v1/attack/objects/technique/T1059.001";

type Reply = { status: number; body: unknown };
type Handler = unknown | ((url: URL, request: Request) => unknown);

export const failure = (status: number, detail: string): Reply => ({ status, body: { detail } });

function isReply(value: unknown): value is Reply {
  return typeof value === "object" && value !== null && "status" in value && "body" in value;
}

/** Answer API calls by path. Returns the addresses that were requested. */
export function stubApi(overrides: Record<string, Handler> = {}): URL[] {
  const handlers: Record<string, Handler> = {
    "/api/v1/session": { member: null, sign_in: false },
    "/api/v1/sources": [source],
    "/api/v1/sources/cisa-kev/runs": [],
    "/api/v1/forecasts/kev-weekly": forecastOverview,
    "/api/v1/scenarios/example": scenarioExample,
    "/api/v1/quantum/standards": quantumStandards,
    "/api/v1/quantum/exposure": (url: URL) => url.searchParams.getAll("name").map(exposureOf),
    "/api/v1/quantum/inventories": [],
    [INVENTORY_PATH]: cryptoInventory,
    [`${INVENTORY_PATH}/plan`]: migrationPlan,
    "/api/v1/exercises": exercises,
    [EXERCISE_PATH]: exerciseRun,
    "/api/v1/attack/releases": [attackRelease, { ...attackRelease, version: "20.1" }],
    "/api/v1/overview": overview,
    "/api/v1/attack/matrix": attackMatrix,
    "/api/v1/attack/objects": attackPage,
    [TECHNIQUE_PATH]: technique,
    [`${TECHNIQUE_PATH}/relationships`]: [attackRelation],
    [`${TECHNIQUE_PATH}/vulnerabilities`]: { items: [claim], total: 1, limit: 25, offset: 0 },
    [`/api/v1/graph/vulnerability/${detail.cve_id}`]: neighbours,
    "/api/v1/vulnerabilities": page,
    [`/api/v1/vulnerabilities/${detail.cve_id}`]: detail,
    [`/api/v1/vulnerabilities/${detail.cve_id}/epss`]: epssHistory,
    [`/api/v1/vulnerabilities/${detail.cve_id}/evidence`]: [evidence],
    [`/api/v1/vulnerabilities/${detail.cve_id}/techniques`]: [claim],
    ...overrides,
  };
  const requests: URL[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const url = new URL(request.url);
    requests.push(url);
    const handler = handlers[url.pathname] ?? failure(404, "Not found.");
    const result = typeof handler === "function" ? await handler(url, request) : handler;
    const { status, body } = isReply(result) ? result : { status: 200, body: result };
    return Response.json(body, { status });
  });
  return requests;
}

function Address() {
  const { pathname, search } = useLocation();
  return <output data-testid="address">{pathname + search}</output>;
}

/** Open an address and wait for the page's code, which a browser fetches then too. */
export async function renderApp(address: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[address]}>
        <App />
        <Address />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await waitFor(() => expect(screen.queryByText("Opening the page")).toBeNull());
  return view;
}
