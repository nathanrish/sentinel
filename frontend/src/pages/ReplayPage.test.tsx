import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { ForecastEvidence, Replay } from "../api/client";
import { failure, forecast, forecastOverview, renderApp, stubApi } from "../test/app";

const AT = "2026-12-24T12:00:00Z";
const EVIDENCE = `/api/v1/forecasts/${forecast.id}/evidence`;

const replay: Replay = {
  at: AT,
  sources: [
    {
      id: "kev",
      name: "CISA KEV",
      retrieved_at: "2026-12-24T09:35:00Z",
      source_version: "2026.12.23",
      snapshot_sha256: "ab12".repeat(16),
    },
  ],
  kev_entries: 1500,
  kev_weeks: [
    { week_start: "2026-12-07", count: 9 },
    { week_start: "2026-12-14", count: 11 },
  ],
  forecasts: [forecast],
  withheld: [],
};

const evidence: ForecastEvidence = {
  source_name: "CISA KEV",
  source_url: "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
  licence: "CC0-1.0",
  retrieved_at: "2026-12-23T19:00:00Z",
  source_version: "2026.12.23",
  snapshot_sha256: "ab12".repeat(16),
  size_bytes: 1_234_567,
  same_data: true,
  same_forecast: true,
};

describe("looking back", () => {
  it("[O4-01.6] says that a result was not known then", async () => {
    stubApi({ "/api/v1/replay": replay });
    await renderApp(`/replay?at=${AT}`);
    const issued = within(await screen.findByRole("region", { name: "Forecasts issued by then" }));
    expect(issued.getByText("The result was not known then.")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: /^Show table/ }));
    const row = screen.getByRole("cell", { name: "28 Dec 2026" }).closest("tr") as HTMLElement;
    expect(within(row).getByText("Not known then")).toBeVisible();
    expect(within(row).getByText("4 to 19")).toBeVisible();
  });

  it("[O4-01.6] shows a result that was known by then", async () => {
    const outcome = {
      count: 37,
      absolute_error: 25.77,
      log_score: 5.1,
      within_interval: false,
      scored_at: "2026-12-21T01:00:00Z",
      snapshot_sha256: "ab".repeat(32),
    };
    stubApi({ "/api/v1/replay": { ...replay, forecasts: [{ ...forecast, outcome }] } });
    await renderApp(`/replay?at=${AT}`);
    expect(await screen.findByText("37 were added. Outside the range.")).toBeVisible();
  });

  it("[O4-01.6] asks for the chosen minute in UTC", async () => {
    const requests = stubApi({
      "/api/v1/replay": replay,
      "/api/v1/forecasts/kev-weekly": forecastOverview,
    });
    await renderApp("/replay");
    expect(await screen.findByRole("link", { name: /^23 Dec 2026, 19:05 UTC/ })).toHaveAttribute(
      "href",
      "/replay?at=2026-12-23T19%3A05%3A00Z",
    );
    const input = screen.getByLabelText("Day and time, in UTC");
    await userEvent.type(input, "2026-12-24T12:00");
    await userEvent.click(screen.getByRole("button", { name: "Look back" }));
    expect(
      await screen.findByRole("heading", { name: "As of 24 Dec 2026, 12:00 UTC" }),
    ).toBeVisible();
    const asked = requests.filter(({ pathname }) => pathname === "/api/v1/replay");
    expect(asked.map(({ searchParams }) => searchParams.get("at"))).toEqual([AT]);
  });

  it("[O4-01.7] says what cannot be shown as it was", async () => {
    stubApi({ "/api/v1/replay": replay });
    await renderApp(`/replay?at=${AT}`);
    expect(
      await screen.findByText(/^CVE records, EPSS scores and ATT&CK cannot be shown/),
    ).toBeVisible();
  });

  it("[O4-01.7] says when nothing had been collected yet", async () => {
    stubApi({
      "/api/v1/replay": { ...replay, sources: [], kev_entries: 0, kev_weeks: [], forecasts: [] },
    });
    await renderApp(`/replay?at=${AT}`);
    expect(await screen.findByText(/^SENTINEL had collected nothing by then/)).toBeVisible();
  });
});

describe("the file behind a forecast", () => {
  it("[O4-01.8] says that it gives the same forecast, and hands it out", async () => {
    stubApi({ [EVIDENCE]: evidence });
    await renderApp(`/forecast/${forecast.id}/evidence`);
    expect(await screen.findByText("The model gives the same forecast again.")).toBeVisible();
    expect(screen.getByText(/^The file gives the same weekly counts/)).toBeVisible();
    expect(screen.getByRole("link", { name: "Download the file" })).toHaveAttribute(
      "href",
      `${EVIDENCE}/file`,
    );
  });

  it.each([
    [{ same_data: false }, /^The file gives other weekly counts/],
    [{ same_forecast: false }, /^The model gives another forecast now/],
    [{ same_forecast: null }, /^The model has changed since/],
  ])("[O4-01.8] says what differs: %o", async (difference, text) => {
    stubApi({ [EVIDENCE]: { ...evidence, ...difference } });
    await renderApp(`/forecast/${forecast.id}/evidence`);
    expect(await screen.findByText(text)).toBeVisible();
  });

  it.each([
    [404, "The file behind this forecast was not kept."],
    [409, "The stored file is not the one that was fetched."],
  ])("[O4-01.8] says that the evidence is lost or changed (%i)", async (status, message) => {
    stubApi({ [EVIDENCE]: failure(status, message) });
    await renderApp(`/forecast/${forecast.id}/evidence`);
    expect(
      await screen.findByRole("heading", { name: "This forecast cannot be checked" }),
    ).toBeVisible();
    expect(screen.getByText(message)).toBeVisible();
  });
});
