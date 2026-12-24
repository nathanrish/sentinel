import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type VulnerabilityPage = components["schemas"]["VulnerabilityPage"];
export type VulnerabilityDetail = components["schemas"]["VulnerabilityDetail"];
export type Severity = components["schemas"]["Severity"];
export type EpssHistoryPoint = components["schemas"]["EpssHistoryPoint"];
export type MainScore = components["schemas"]["MainScore"];
export type CveDetail = components["schemas"]["CveDetail"];
export type AffectedProduct = components["schemas"]["AffectedProduct"];
export type EvidenceEntry = components["schemas"]["EvidenceEntry"];
export type SourceStatus = components["schemas"]["SourceStatus"];
export type ForecastOverview = components["schemas"]["ForecastOverview"];
export type Forecast = components["schemas"]["Forecast"];
export type Run = components["schemas"]["Run"];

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

export const api = {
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
  forecast: (signal: AbortSignal) => unwrap(client.GET("/api/v1/forecasts/kev-weekly", { signal })),
  sources: (signal: AbortSignal) => unwrap(client.GET("/api/v1/sources", { signal })),
  runs: (sourceId: string, signal: AbortSignal) =>
    unwrap(
      client.GET("/api/v1/sources/{source_id}/runs", {
        params: { path: { source_id: sourceId } },
        signal,
      }),
    ),
};
